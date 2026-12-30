import os
import unittest
from pathlib import Path
import psycopg
from reviewed_study_store import reviewed_study_report
from study_curation import create_draft, review_draft

class StoreTests(unittest.TestCase):
    def test_migration_and_rights(self):
        with psycopg.connect(os.environ["BLOCK7_TEST_DATABASE_URL"]) as conn:
            conn.execute("CREATE SCHEMA block7_test")
            conn.execute("SET LOCAL search_path TO block7_test")
            conn.execute("CREATE TABLE library_document(document_id text PRIMARY KEY, rights_status text, processing_status text, document_type text DEFAULT 'JOURNAL_ARTICLE')")
            # Isolated transaction; CI uses a disposable database.
            sql = (Path(__file__).parent / "migrations/postgres/005_reviewed_studies.sql").read_text()
            conn.execute(sql)
            conn.execute(sql)
            for doc, rights, status in [
                ("open", "OPEN_ACCESS_REUSE_ALLOWED", "EXTRACTED"),
                ("restricted", "METADATA_ONLY", "EXTRACTED"),
                ("metadata", "OPEN_ACCESS_REUSE_ALLOWED", "METADATA_REVIEW")]:
                conn.execute("INSERT INTO library_document(document_id,rights_status,processing_status) VALUES (%s,%s,%s)", (doc, rights, status))
                conn.execute("""INSERT INTO library_reviewed_study_outcome
                    (outcome_id,document_id,source_locator,reviewer_id,review_status,design,
                    population,intervention,comparator,outcome,timepoint,direction,limitations,reviewed_at)
                    VALUES (%s,%s,'fixture','test','VERIFIED','RCT','adult','A','B','X','8 weeks','BENEFIT','synthetic',now())""", (doc,doc))
            report = reviewed_study_report(conn, ["open","restricted","metadata"])
            self.assertEqual(report["comparisons"][0]["study_count"], 1)
            self.assertEqual(reviewed_study_report(conn, ["restricted"])["comparisons"], [])
            payload = dict(document_id="open", source_locator="fixture", reviewer_id="test",
                           design="RCT", population="adult", intervention="A", comparator="B",
                           outcome="Y", timepoint="8 weeks", direction="BENEFIT", limitations="synthetic")
            with self.assertRaises(ValueError):
                create_draft(conn, dict(payload, document_id="metadata"))
            draft = create_draft(conn, payload)
            self.assertEqual(len(reviewed_study_report(conn, ["open"])["comparisons"]), 1)
            with self.assertRaises(ValueError):
                review_draft(conn, draft["outcome_id"], "test", "VERIFIED", False)
            review_draft(conn, draft["outcome_id"], "test", "VERIFIED", True)
            self.assertEqual(len(reviewed_study_report(conn, ["open"])["comparisons"]), 2)
            conn.rollback()
