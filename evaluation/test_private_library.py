"""Offline regression tests for local staging. Uses only synthetic passages."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
from private_index import Library, pharmacopoeia_leads
from search_private import search


class StagingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "index"
        self.library = Library(self.folder)
        self.addCleanup(self.library.db.close)

    def add(self, title="Test", raw=b"test", doi="10.0000/test", lic="by"):
        return self.library.add(
            title,
            "OTHER",
            "test",
            "https://example.org",
            f"https://creativecommons.org/licenses/{lic}/4.0/",
            "fixture",
            raw,
            [("Section 1", "Source passage on nutrition.")],
            doi,
        )

    def test_citation(self):
        self.add()
        self.library.finish()
        (hit,) = search(self.folder, "nutrition")
        self.assertEqual(hit["source_locator"], "Section 1")
        self.assertEqual(hit["doi"], "10.0000/test")

    def test_deduplication(self):
        self.assertTrue(self.add())
        self.assertFalse(self.add("Test", b"other", "10.0000/other"))
        self.assertFalse(self.add("Other", b"other", "10.0000/TEST"))
        self.assertFalse(self.add("Other", b"test", "10.0000/other"))
        self.assertEqual(len(list(self.library.assets.iterdir())), 1)

    def test_restricted(self):
        for lic in ("by-nc", "by-nd", "unknown"):
            with self.assertRaises(ValueError):
                self.add(lic=lic)
        self.assertFalse(list(self.library.assets.iterdir()))

    def test_metadata(self):
        leads = pharmacopoeia_leads(self.library.db)
        self.assertEqual(len(leads), 12)
        self.library.finish()
        self.assertFalse(search(self.folder, "Pharmacopoeia"))

    def test_existing_directory_is_protected(self):
        with self.assertRaises(FileExistsError):
            Library(self.folder)
