import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from acquire_library import article, fetch, licence, PINS
from open_library import SCHEMA, install, search
import research_api as api

META = {"license":"cc by", "pmcid":"PMC123", "isOpenAccess":"Y", "doi":"10.1234/abc",
        "authorString":"Author"}
XML = ('''<article article-type="research-article"><front><article-meta>
<article-id pub-id-type="pmcid">PMC123</article-id><article-id pub-id-type="doi">10.1234/abc</article-id>
<title-group><article-title>Example</article-title></title-group>
<permissions><license><license_ref>https://creativecommons.org/licenses/by/4.0/</license_ref>
<license-p>Creative Commons Attribution</license-p></license></permissions></article-meta></front>
<body><fig><p>Excluded figure</p></fig><sec><p id="p1">''' +
       'Cardiac valves limit reverse flow. '*18 + '</p></sec></body></article>').encode()


class LibraryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"test.sqlite"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)
        self.doc = article(META, XML, "https://example.org/source")

    def test_dedup_and_exact_provenance(self):
        self.assertEqual(install(self.db, **self.doc), 1)
        for changes in ({}, dict(key="other", sha="other", doi=None),
                        dict(key="another", sha="different", rows=[("a","Different")])):
            self.assertEqual(install(self.db, **(self.doc | changes)), 0)
        hit, = search(self.path, 'cardiac " OR *')
        self.assertEqual(hit["text"], self.doc["rows"][0][1])
        self.assertEqual(hit["source_identifier"], "p1")
        self.assertEqual(hit["evidence_type"], "UNREVIEWED_PUBLICATION")
        self.assertNotIn("Excluded", hit["text"])
        self.assertEqual(search(self.path, '"***'), [])

    def test_ineligible_and_invalid_articles(self):
        for old, new in [(b"PMC123", b"PMC124"), (b"by/4", b"by-nc/4"),
                         (b"Creative Commons Attribution", b"CC BY-ND"),
                         (b"10.1234/abc", b"10.1234/xyz"), (b'research-article', b'retraction')]:
            with self.assertRaises(ValueError):
                article(META, XML.replace(old,new), "")
        for prefix in (b'<!DOCTYPE article [<!ENTITY a "x">]>', b'<!DOCTYPE article SYSTEM "a">'):
            with self.assertRaises(ValueError):
                article(META, prefix + XML, "")
        with self.assertRaises(ValueError):
            article(META | {"title":"Retracted publication"}, XML, "")

    def test_rollback(self):
        with self.assertRaises(sqlite3.IntegrityError):
            install(self.db, **(self.doc | {"rows":[("x","first"), ("x","second")]}))
        for table in ("editions", "paragraphs", "words"):
            self.assertEqual(self.db.execute("SELECT count(*) FROM "+table).fetchone()[0], 0)

    def test_edition_integrity(self):
        with self.assertRaises(ValueError):
            fetch(self.path, "", True, next(iter(PINS["sarit"]["files"].values())))
        for invalid in ["by-nc", "by-nd", "by-nc-sa", "by-sa"]:
            with self.assertRaises(ValueError):
                licence(["https://creativecommons.org/licenses/"+invalid+"/4.0/"])

    def test_conversation_fallback(self):
        install(self.db, **self.doc)
        handler = object.__new__(api.Handler)
        handler.path = "/api/ask"
        raw = json.dumps({"question":"cardiac valves"}).encode()
        handler.headers = {"Content-Length":str(len(raw))}
        handler.rfile = io.BytesIO(raw)
        handler.send_json = lambda obj, status=200: obj
        with patch.dict(os.environ, AYURBIOME_OPEN_INDEX=str(self.path)), patch(
                "classical_retrieval.retrieve", return_value=[]), patch.object(
                api,"ask_gemini",side_effect=RuntimeError):
            reply = handler.do_POST()
        hit, = [s for s in reply["sources"] if s.get("document_id")=="PMC123"]
        self.assertEqual(hit["original_passage"], self.doc["rows"][0][1])
        token = "["+hit["source_id"]+"]"
        self.assertTrue(api.grounded('"Cardiac valves" '+token+'.',reply["sources"]))
        self.assertFalse(api.grounded('"Fabricated" '+token+'.',reply["sources"]))
        self.assertFalse(api.grounded('Clinical efficacy '+token+'.',reply["sources"]))
