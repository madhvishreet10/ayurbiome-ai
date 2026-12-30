"""Run after building SQLite. Set BLOCK6_TEST_DSN only to a disposable database."""

import json
import os
from pathlib import Path
import threading
import time
import unittest
from unittest.mock import patch
import urllib.request
import uuid

import psycopg
from psycopg.conninfo import make_conninfo
import classical_retrieval as cr
import research_api as api

HERE = Path(__file__).parent
EVAL = HERE.parents[1] / "evaluation"
REFS = {
    r["id"]: r["references"][0]
    for r in json.loads((EVAL / "academic_benchmark_v0.1.json").read_text())["records"]
    if r["references"]
}
CASES = json.loads((EVAL / "multilingual_cases.json").read_text())["cases"]


class Unit(unittest.TestCase):
    def test_context(self):
        self.assertEqual(
            cr.contextualize("And Pitta?", ["Vata qualities"]), "And Pitta? guna"
        )
        self.assertIn("vata", cr.contextualize("इसके गुण?", ["वात"]))
        self.assertEqual(cr.contextualize("Explain fever", ["Vata"]), "Explain fever")

    def test_guard(self):
        cat = [{"source_id": "S1", "original_passage": "śītaḥ"}]
        for answer in [
            "No reference",
            "a [S2]",
            "a [S1] [fake]",
            "cures acne [S1]",
            "PMID 33 [S1]",
            "“invented” [S1]",
            "Unsupported. Yes [S1].",
        ]:
            self.assertFalse(api.grounded(answer, cat), answer)
        self.assertTrue(api.grounded("“śītaḥ” [S1].", cat))

    def test_evidence_scope(self):
        classical = [{"source_id": "S1", "evidence_type": "CLASSICAL_STATEMENT"}]
        for text in [
            "A randomized trial confirmed benefit [S1].",
            "See BS.1.1.2 [S1].",
            "See generated-222 [S1].",
            "See S8 [S1].",
        ]:
            self.assertFalse(api.grounded(text, classical))

    def test_multilingual_concepts(self):
        for q, keys in [
            ("मन के दो दोष", {"manas", "dvividha", "dosha"}),
            ("three doshas", {"trividha", "dosha"}),
            ("roga and imbalance", {"vyadhi", "vikriti"}),
            ("patient examination", {"rogin", "pariksha"}),
        ]:
            self.assertTrue(keys <= cr.concepts(cr.fold(q)))
        self.assertEqual(len(cr.approved("bhela")), 1)
        self.assertEqual(cr.anchors("su.1.1.8.3", set()), ["su.1.1.8.3"])

    def test_semantics(self):
        self.assertGreater(cr.cosine({"mala"}, cr.dimensions("mūtra")), 0)
        self.assertEqual(cr.cosine({"mala"}, {"kapha"}), 0)


@unittest.skipUnless(os.getenv("BLOCK6_TEST_DSN"), "requires disposable PostgreSQL")
class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = "test_" + uuid.uuid4().hex
        db = psycopg.connect(os.environ["BLOCK6_TEST_DSN"], autocommit=True)
        cls.db = db
        cls.addClassCleanup(db.close)
        db.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        db.execute("CREATE SCHEMA " + schema)
        cls.addClassCleanup(db.execute, "DROP SCHEMA " + schema + " CASCADE")
        db.execute("SET search_path TO " + schema + ",public")
        env = patch.dict(
            os.environ,
            LIBRARY_DATABASE_URL=make_conninfo(
                os.environ["BLOCK6_TEST_DSN"],
                options="-c search_path=" + schema + ",public",
            ),
        )
        env.start()
        cls.addClassCleanup(env.stop)
        for prefix in ("002", "003", "004", "003", "004"):
            db.execute(
                next((HERE / "migrations/postgres").glob(prefix + "*")).read_text()
            )
        ah, ca = cr.approved("hridaya")[0], cr.approved("charaka")[0]
        cls.ah = ah[0]
        for doc, url, lic, lu in (ah, ca):
            db.execute(
                """INSERT INTO library_document(document_id,title,document_type,publisher,
                source_url,licence_name,licence_url,rights_status,rights_notes,processing_status)
                VALUES(%s,%s,'CLASSICAL_TEXT','SARIT',%s,%s,%s,'OPEN_ACCESS_REUSE_ALLOWED',
                'test credit','EXTRACTED')""",
                (doc, doc, url, lic, lu),
            )
        for i, r in enumerate(
            list(REFS.values())
            + [
                dict(locator="Ca.1.1.023", passage="vātaḥ pittaṃ"),
                dict(locator="Ca.1.1.024", passage="mūtra"),
            ]
        ):
            doc = ah[0] if i < 5 else ca[0]
            db.execute(
                "INSERT INTO library_section(section_id,document_id,section_type,source_locator) VALUES(%s,%s,'VERSE',%s)",
                (str(i), doc, r["locator"]),
            )
            db.execute(
                """INSERT INTO library_passage(passage_id,document_id,section_id,passage_number,text_content,extraction_method)
                        VALUES(%s,%s,%s,%s,%s,'TEI_XML')""",
                (str(i), doc, str(i), i, r["passage"]),
            )
        n = int(os.getenv("BLOCK6_NOISE", 0))
        if n:
            db.execute(
                """INSERT INTO library_section(section_id,document_id,section_type,source_locator)
                SELECT i::text,%s,'VERSE','Ca.2.1.'||i FROM generate_series(100,99+%s) i""",
                (ca[0], n),
            )
            db.execute(
                """INSERT INTO library_passage(passage_id,document_id,section_id,passage_number,text_content,extraction_method)
                SELECT i::text,%s,i::text,i,md5(i::text)||' agni','TEI_XML' FROM generate_series(100,99+%s) i""",
                (ca[0], n),
            )
        db.execute("ANALYZE library_passage")
        db.execute("ANALYZE library_section")
        with db.transaction():
            cr.index_vectors(db)
        for table in (
            "library_section",
            "library_passage",
            "library_document",
            "classical_vector",
        ):
            db.execute("VACUUM ANALYZE " + table)

    def test_multilingual(self):
        for case in CASES:
            ref = REFS[case["benchmark_id"]]
            for q in case["variants"].values():
                with self.subTest(q=q):
                    row = cr.retrieve(q)[0]
                    self.assertEqual(
                        (row["source_identifier"], row["text"]),
                        (ref["locator"], ref["passage"]),
                    )
        for q in ("वातस्य गुणाः", "vāta guṇāḥ", "vāta के गुण"):
            self.assertEqual(cr.retrieve(q)[0]["source_identifier"], "Ah.1.1.011a")

    def test_compare(self):
        rows = cr.retrieve("Compare Vata Pitta Kapha qualities")
        self.assertEqual(
            {r["source_identifier"] for r in rows[:3]},
            {"Ah.1.1.011a", "Ah.1.1.011c", "Ah.1.1.012a"},
        )
        self.assertEqual(len({r["document_id"] for r in rows}), 2)
        self.assertTrue(
            all(r["document_id"] != self.ah for r in cr.retrieve("Charaka vata"))
        )

    def test_numeric_locators(self):
        self.assertEqual(
            {r["source_identifier"] for r in cr.retrieve("Ah.1.1.11")},
            {"Ah.1.1.011a", "Ah.1.1.011c"},
        )
        self.assertFalse(cr.retrieve("Ah.1.1.1"))
        self.assertFalse(cr.retrieve("Ca.1.1.02"))

    def test_vector_refresh(self):
        with self.db.transaction():
            self.db.execute(
                "UPDATE classical_vector SET content_hash='outdated' WHERE passage_id='6'"
            )
        try:
            self.assertNotIn("mūtra", [r["text"] for r in cr.retrieve("wastes")])
        finally:
            with self.db.transaction():
                cr.index_vectors(self.db)
        self.assertIn("mūtra", [r["text"] for r in cr.retrieve("wastes")])

    def test_vector_only(self):
        self.assertIn("mūtra", [r["text"] for r in cr.retrieve("wastes")])

    def test_rights(self):
        for column, value in [
            ("rights_status", "METADATA_ONLY"),
            ("access_scope", "RESTRICTED"),
            ("licence_name", None),
        ]:
            original = self.db.execute(
                "SELECT " + column + " FROM library_document WHERE document_id=%s",
                (self.ah,),
            ).fetchone()[0]
            try:
                self.db.execute(
                    "UPDATE library_document SET "
                    + column
                    + "=%s WHERE document_id=%s",
                    (value, self.ah),
                )
                self.assertFalse(cr.retrieve("Ah.1.1.011a"))
                self.assertFalse(cr.retrieve("Hridaya Vata qualities"))
            finally:
                self.db.execute(
                    "UPDATE library_document SET "
                    + column
                    + "=%s WHERE document_id=%s",
                    (original, self.ah),
                )

    def test_cancel_preserves_locator(self):
        arm = cr.lexical_arm

        def slow(group):
            return arm(group).replace(
                "LIMIT 32", "AND (SELECT pg_sleep(4)) IS NOT NULL LIMIT 32"
            )

        with patch.object(cr, "lexical_arm", slow):
            self.assertEqual(
                cr.retrieve("Vata qualities")[0]["source_identifier"], "Ah.1.1.011a"
            )

    def test_http(self):
        with api.ThreadingHTTPServer(("127.0.0.1", 0), api.Handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = "http://127.0.0.1:" + str(server.server_port)
            try:
                import smoke_block6

                smoke_block6.check(base)
                for route in ["/health", "/api/classical/search?q=Ah.1.1.011a"]:
                    with urllib.request.urlopen(base + route) as response:
                        self.assertTrue(json.load(response))
                for result in ("śītaḥ [S1].", "Fake [S999].", TimeoutError()):
                    with patch.object(api, "ask_gemini", side_effect=[result]):
                        with urllib.request.urlopen(
                            base + "/api/ask", b'{"question":"Vata qualities"}'
                        ) as response:
                            body = json.load(response)
                            self.assertEqual(
                                "degraded" in body, result != "śītaḥ [S1]."
                            )
                            self.assertTrue(
                                any(
                                    s.get("original_passage")
                                    == REFS["AB-001"]["passage"]
                                    for s in body["sources"]
                                )
                            )
            finally:
                server.shutdown()

    def test_benchmark(self):
        if not os.getenv("BLOCK6_NOISE"):
            self.skipTest("optional performance run")
        times = []
        for q in [
            "Ah.1.1.011a",
            "Vata qualities",
            "agni",
            "compare pitta and kapha",
        ] * 10:
            start = time.perf_counter()
            self.assertTrue(cr.retrieve(q))
            times.append((time.perf_counter() - start) * 1000)
        print(
            "40 queries ms p50/p95/max",
            *[round(sorted(times)[i], 2) for i in (19, 37, 39)],
        )
        for table, condition in [
            ("library_section", "lower(source_locator) LIKE 'ah.1.1.011a%'"),
            ("library_passage p", cr.LEX + " LIKE '%pitta%'"),
            ("classical_vector", "dimensions && ARRAY['pitta']"),
        ]:
            print(
                *[
                    r[0]
                    for r in self.db.execute(
                        "EXPLAIN ANALYZE SELECT * FROM " + table + " WHERE " + condition
                    )
                    if "Scan" in r[0]
                ]
            )


if __name__ == "__main__":
    unittest.main()
