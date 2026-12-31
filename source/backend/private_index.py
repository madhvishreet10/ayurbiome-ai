"""Build a new private SQLite library from reviewed source snapshots, never a server DB."""

import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import import_sarit_catalog as sarit
from select_elife import CC, HREF, text

HERE = Path(__file__).parent
GPL = "https://www.gnu.org/licenses/gpl-3.0.html"
GITHUB = "https://github.com/"
SA = re.compile(r"https?://creativecommons.org/licenses/by-sa/[34]\.0/?")


def SHA(b):
    return hashlib.sha256(b).hexdigest()


class Library:
    def __init__(self, out):
        out.mkdir(mode=0o700)
        self.assets = out / "assets"
        self.assets.mkdir()
        self.db = sqlite3.connect(out / "library.sqlite")
        self.db.executescript((HERE / "library_schema.sql").read_text())
        self.db.executescript("""
            CREATE UNIQUE INDEX unique_doi ON library_document(lower(doi));
            CREATE UNIQUE INDEX unique_title ON library_document(lower(trim(title)));
            CREATE TABLE collection(document_id TEXT PRIMARY KEY REFERENCES library_document, category TEXT);
            CREATE VIRTUAL TABLE search USING fts5(text_content, content='library_passage',
                content_rowid='rowid', tokenize='unicode61 remove_diacritics 2');
        """)

    @classmethod
    def copy_snapshot(cls, old, out):
        """Create an isolated working copy, refusing any existing target."""
        import shutil

        if out.resolve().is_relative_to(old.resolve()):
            raise ValueError("Output must be outside input")
        shutil.copytree(old, out)
        lib = cls.__new__(cls)
        lib.assets = out / "assets"
        lib.db = sqlite3.connect(out / "library.sqlite")
        lib.db.execute("PRAGMA foreign_keys=ON")
        return lib

    def add(
        self,
        title,
        kind,
        category,
        url,
        lic,
        attribution,
        raw,
        rows,
        doi=None,
        ext="xml",
    ):
        if not (lic == GPL or CC.fullmatch(lic) or SA.fullmatch(lic)):
            raise ValueError("Unapproved license")
        digest = SHA(raw)
        if self.db.execute(
            """SELECT 1 FROM library_document WHERE canonical_sha256=?
                OR lower(doi)=lower(?) OR lower(trim(title))=lower(trim(?))""",
            (digest, doi, title),
        ).fetchone():
            return False
        key = digest + "." + ext
        name = (
            "CC BY"
            + ("-SA " if SA.fullmatch(lic) else " ")
            + lic.rstrip("/").split("/")[-1]
        )
        if lic == GPL:
            name = "GPL-3.0"
        self.db.execute(
            """INSERT INTO library_document(document_id,title,document_type,source_url,
          licence_name,licence_url,rights_status,rights_notes,processing_status,canonical_sha256,doi)
          VALUES(?,?,?,?,?,?,'OPEN_ACCESS_REUSE_ALLOWED',?,'INDEXED',?,?)""",
            (
                digest,
                title,
                kind,
                url,
                name,
                lic,
                attribution
                + " | Extracted text, whitespace normalized. See source for credits and exceptions.",
                digest,
                doi,
            ),
        )
        self.db.execute("INSERT INTO collection VALUES(?,?)", (digest, category))
        self.db.execute(
            """INSERT INTO library_asset(asset_id,document_id,asset_role,object_store_key,
            file_size_bytes,sha256) VALUES(?,?,'ORIGINAL',?,?,?)""",
            (digest, digest, "assets/" + key, len(raw), digest),
        )
        (self.assets / key).write_bytes(raw)
        n = 0
        for loc, value in rows:
            value = " ".join(value.split())
            if not value:
                continue
            n += 1
            ident = f"{digest}:{n}"
            self.db.execute(
                """INSERT INTO library_section(section_id,document_id,section_type,
              sequence_number,source_locator) VALUES(?,?,'SOURCE_FRAGMENT',?,?)""",
                (ident, digest, n, loc),
            )
            self.db.execute(
                """INSERT INTO library_passage(passage_id,document_id,section_id,
              passage_number,text_content,content_sha256) VALUES(?,?,?,?,?,?)""",
                (ident, digest, ident, n, value, SHA(value.encode())),
            )
        if not n:
            raise ValueError(title)
        return True

    def finish(self):
        self.db.execute("INSERT INTO search(search) VALUES('rebuild')")
        self.db.execute("INSERT INTO search(search,rank) VALUES('integrity-check',1)")
        self.db.commit()
        print(
            self.db.execute(
                "SELECT category,count(*) FROM collection GROUP BY category"
            ).fetchall()
        )
        self.db.close()


def classics(lib, src):
    for item in json.loads((src / "sarit.json").read_text()):
        path = src / item["name"]
        if not path.is_file() or path.suffix != ".xml":
            continue
        raw = path.read_bytes()
        root = ET.fromstring(raw)
        header = root.find(".//{*}teiHeader")
        licenses = {
            v for node in header.iter() for v in node.attrib.values() if SA.fullmatch(v)
        }
        if len(licenses) != 1:
            raise ValueError(path)
        title = " — ".join(text(t) for t in header.findall(".//{*}titleStmt/{*}title"))
        if path.name == "ayurvedasutram.xml":
            if (
                hashlib.sha1(
                    b"blob " + str(len(raw)).encode() + b"\0" + raw
                ).hexdigest()
                != item["sha"]
            ):
                raise ValueError(path)
            rows = []
            for node in root.find(".//{*}body").iter():
                if node.tag == sarit.NS + "label":
                    label = text(node)
                if node.tag == sarit.NS + "item":
                    rows.append((label, text(node)))
        else:
            try:
                rows = sarit.parse(raw, item["sha"])
            except ValueError as exc:
                if str(exc) != "Duplicate verse identifier":
                    raise
                rows = sarit.parse(raw, item["sha"], True)
        kind = (
            "COMMENTARY"
            if "commentary" in title.lower() or path.name.startswith("arunadatta")
            else "CLASSICAL_TEXT"
        )
        lib.add(
            title,
            kind,
            "SARIT",
            item["html_url"],
            licenses.pop(),
            "SARIT " + item["sha"] + " " + text(header.find(".//{*}titleStmt")),
            raw,
            rows,
        )


def textbooks(lib, src):
    for path in sorted(src.glob("*.zip")):
        with zipfile.ZipFile(path) as z:
            for entry in z.namelist():
                if not entry.startswith("collections/"):
                    continue
                c = ET.fromstring(z.read(entry))
                title = text(c.find(".//{*}title"))
                if title.startswith(
                    (
                        "Introductory Business",
                        "Biology for AP",
                        "Principles of Data",
                        "Statistics",
                    )
                ):
                    continue
                license = c.find(".//{*}license").get("url")
                if not CC.fullmatch(license):
                    continue
                rows = []
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w", 8) as book:
                    book.writestr(entry, z.read(entry))
                    for node in c.findall(".//{*}module"):
                        mid = node.get("document")
                        name = f"modules/{mid}/index.cnxml"
                        raw = z.read(name)
                        module = ET.fromstring(raw)
                        for notice in module.findall(".//{*}license"):
                            if not CC.fullmatch(notice.get("url", "")):
                                raise ValueError(name)
                        book.writestr(name, raw)
                        for i, para in enumerate(module.findall(".//{*}para"), 1):
                            if (
                                "Lorem ipsum" in text(para)
                                or text(para).lower() == "placeholder text"
                            ):
                                continue
                            rows.append(
                                (mid + "#" + para.get("id", f"para-{i}"), text(para))
                            )
                url = (
                    GITHUB
                    + "openstax/osbooks-"
                    + path.stem
                    + "/blob/"
                    + z.read("commit").decode()
                    + "/"
                    + entry
                )
                category = "methods" if "Statistics" in title else "OpenStax"
                lib.add(
                    title,
                    "TEXTBOOK",
                    category,
                    url,
                    license,
                    "OpenStax, Rice University. XML text only, media excluded.",
                    buffer.getvalue(),
                    rows,
                    ext="zip",
                )


def lessons(lib, src):
    for path in sorted(src.glob("*.lessons")):
        with zipfile.ZipFile(path) as z:
            if b"creativecommons.org/licenses/by/4.0" not in z.read("LICENSE"):
                raise ValueError(path)
            title = re.search(
                "^title: (.*)", z.read("config.yaml").decode(), re.MULTILINE
            )[1].strip("'")
            rows = [
                (entry + "#block-" + str(i), block)
                for entry in sorted(z.namelist())
                if entry.startswith("episodes/")
                for i, block in enumerate(z.read(entry).decode().split("\n\n"), 1)
                if len(block.strip()) > 50 and "```" not in block
            ]
            lib.add(
                title,
                "OTHER",
                "methods",
                GITHUB + z.read("source").decode(),
                "https://creativecommons.org/licenses/by/4.0/",
                "The Carpentries, instructional prose only",
                path.read_bytes(),
                rows,
                ext="zip",
            )


def lexicons(lib, src):
    for path in sorted(src.glob("*.lex")):
        with zipfile.ZipFile(path) as z:
            header = z.read("header.xml").decode()
            if not re.search(
                r"<availability>\s*<p>GNU GPL v3\.0\.</p>\s*</availability>", header
            ):
                raise ValueError(path)
            title = re.search(r'<title type="main">([^<]+)', header)[1]
            content = z.read("entries.txt").decode()
            rows = [
                (path.stem + " L" + n + " p." + page, entry)
                for n, page, entry in re.findall(
                    r"<L>([^<]+)<pc>(\d+)(.*?)<LEND>", content, re.DOTALL
                )
            ]
            if len(rows) != content.count("<L>"):
                raise ValueError(path)
            url = (
                GITHUB
                + "sanskrit-lexicon/csl-orig/tree/"
                + z.read("commit").decode()
                + "/v02/"
                + path.stem
            )
            lib.add(
                title,
                "OTHER",
                "Cologne lexica",
                url,
                GPL,
                "Cologne Sanskrit Lexicon. Retain source and GPL terms.",
                path.read_bytes(),
                rows,
                ext="zip",
            )


def metadata(lib, src):
    records = json.loads((HERE / "catalogs/nighantu_candidates.json").read_text())[
        "records"
    ]
    pending = [
        (
            r["title"],
            r["collection_url"],
            "Verify individual NIIMH edition and obtain reuse grant",
        )
        for r in records
        if r["title"] != "Abhidhanaratnamala"
    ]
    pending.extend(json.loads((src / "who.json").read_text()))
    pending.extend(
        [
            (
                "Organic Chemistry",
                GITHUB + "openstax/osbooks-organic-chemistry",
                "CC BY-NC-SA 4.0",
            ),
            (
                "Chemistry Foundations for Medicine",
                GITHUB + "nusmedicine/chemistry",
                "No confirmed content licence",
            ),
            (
                "Statistical Thinking for the 21st Century",
                GITHUB + "statsthinking21/statsthinking21-core",
                "CC BY-NC 4.0",
            ),
            ("R for Data Science", GITHUB + "hadley/r4ds", "CC BY-NC-ND 3.0 US"),
        ]
    )
    for title, url, reason in pending:
        lib.db.execute(
            """INSERT INTO library_document(document_id,title,document_type,source_url,
            rights_status,rights_notes,processing_status) VALUES(?,?,'OTHER',?,'METADATA_ONLY',?,'METADATA_REVIEW')""",
            (SHA((title + url).encode()), title, url, reason),
        )
    pending.extend(pharmacopoeia_leads(lib.db))
    save_permissions(lib.assets.parent, pending)


def pharmacopoeia_leads(db):
    """Preserve the actual IMPPAT citation strings without inferring editions."""
    leads = []
    for source, kind, series in [
        ("Single", "PHARMACOPOEIA", "Ayurvedic Pharmacopoeia of India"),
        ("Poly", "FORMULARY", "Ayurvedic Formulary of India"),
    ]:
        path = HERE / f"IMPPAT_{source}HerbalFormulations.tsv"
        with path.open(encoding="utf-8") as handle:
            refs = {
                isbn
                for row in csv.reader(handle, delimiter="\t")
                for isbn in re.findall(r"ISBN:(\d+[Xx]?)", row[10])
            }
        for isbn in sorted(refs):
            title = f"{series} — ISBN {isbn}"
            url = path.name + "#ISBN:" + isbn
            reason = "IMPPAT citation only. Confirm edition, publisher and PCIM&H reuse terms."
            db.execute(
                """INSERT INTO library_document(document_id,title,document_type,isbn,
                source_url,rights_status,rights_notes,processing_status)
                VALUES(?,?,?,?,?,'METADATA_ONLY',?,'METADATA_REVIEW')""",
                (SHA(title.encode()), title, kind, isbn, url, reason),
            )
            leads.append((title, url, reason))
    return leads


def save_permissions(folder, pending):
    (folder / "permissions.json").write_text(
        json.dumps(pending, indent=2, ensure_ascii=False)
    )


def articles(lib, src):
    commit = (src / "elife.commit").read_text().strip()
    count = 0
    for _, _, filename, _ in json.loads((src / "papers.json").read_text()):
        raw = (src / "papers" / filename).read_bytes()
        root = ET.fromstring(raw)
        meta = root.find("front/article-meta")
        doi = meta.findtext("article-id[@pub-id-type='doi']")
        license = meta.find("permissions/license").get(HREF)
        title = text(meta.find("title-group/article-title"))
        url = (
            GITHUB
            + "elifesciences/elife-article-xml/blob/"
            + commit
            + "/articles/"
            + filename
        )
        rows = [
            (doi + "#" + p.get("id", f"body-p-{i}"), text(p))
            for i, p in enumerate(root.findall("body//p"), 1)
        ]
        count += lib.add(
            title,
            "JOURNAL_ARTICLE",
            "eLife",
            url,
            license,
            "eLife " + text(meta.find("permissions/copyright-statement")),
            raw,
            rows,
            doi,
        )
        if count == 1000:
            break


if __name__ == "__main__":
    os.umask(0o077)
    src, out = map(Path, sys.argv[1:])
    lib = Library(out)
    classics(lib, src)
    textbooks(lib, src)
    lessons(lib, src)
    lexicons(lib, src)
    metadata(lib, src)
    articles(lib, src)
    lib.finish()
