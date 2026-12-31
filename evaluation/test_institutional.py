"""Offline checks for incremental acquisition and permission handling."""

import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
from expand_private import add_paper
from institutional_sources import inspect_article
from private_index import Library


class InstitutionalTests(unittest.TestCase):
    item: ClassVar = {
        "pmcid": "PMC123",
        "doi": "10.1000/xyz",
        "title": "Example",
        "license": "cc by",
        "authorString": "Authors",
        "pubYear": "2024",
        "group": "Ayurveda research",
    }
    raw = (
        b'<article article-type="research-article"><front><article-meta>'
        b'<article-id pub-id-type="doi">10.1000/XYZ</article-id>'
        b'<article-id pub-id-type="pmcid">PMC123</article-id>'
        b"<permissions><license><license-p>https://creativecommons.org/licenses/by/4.0/</license-p></license></permissions>"
        b'</article-meta></front><body><p id="p1">'
        + b"nutrition " * 200
        + b"</p></body></article>"
    )

    def test_licence_and_id(self):
        lic, rows = inspect_article(self.raw, self.item)
        self.assertEqual(lic, "https://creativecommons.org/licenses/by/4.0/")
        self.assertEqual(rows[0][0], "PMC123#p1")
        for old, new in [
            (b"by/", b"by-nc/"),
            (b"by/", b"by-nd/"),
            (b"XYZ", b"ABC"),
            (b"PMC123", b"PMC321"),
            (b"research-article", b"retraction"),
        ]:
            self.assertIsNone(inspect_article(self.raw.replace(old, new), self.item))

    def test_incremental_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            Library(base).finish()
            before = (base / "library.sqlite").read_bytes()
            lib = Library.copy_snapshot(base, Path(tmp) / "next")
            file = Path(tmp) / "source.xml"
            file.write_bytes(self.raw)
            pending = []
            add_paper(lib, file, self.item, pending)
            add_paper(lib, file, self.item, pending)
            add_paper(
                lib,
                file,
                dict(
                    self.item,
                    pmcid="PMC222",
                    title="Restricted",
                    license="cc by-nc",
                    doi="10.1000/other",
                ),
                pending,
            )
            self.assertEqual(len(pending), 1)
            self.assertEqual(len(list(lib.assets.iterdir())), 1)
            lib.finish()
            self.assertEqual(before, (base / "library.sqlite").read_bytes())
