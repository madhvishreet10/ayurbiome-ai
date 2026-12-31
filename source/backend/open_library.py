"""Private, append-only SQLite passage store. Set AYURBIOME_OPEN_INDEX for read-only chat access."""
import hashlib
import re
import sqlite3
from pathlib import Path

from classical_retrieval import fold, concepts

SCHEMA = """
CREATE TABLE IF NOT EXISTS editions(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, source TEXT NOT NULL,
 licence TEXT NOT NULL, credit TEXT NOT NULL, sha256 TEXT UNIQUE NOT NULL,
 content TEXT UNIQUE NOT NULL, doi TEXT UNIQUE, acquired_from TEXT NOT NULL,
 created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS paragraphs(
 id INTEGER PRIMARY KEY, edition TEXT REFERENCES editions(id), locator TEXT NOT NULL,
 original TEXT NOT NULL, UNIQUE(edition,locator));
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(normalized, tokenize='unicode61');
"""
TYPES = {"SARIT": "CLASSICAL_STATEMENT", "OPENSTAX": "TEXTBOOK_BACKGROUND",
         "JATS": "UNREVIEWED_PUBLICATION"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def install(db, *, key, kind, title, source, licence, credit, sha, rows, origin, doi=None):
    if not rows or not title or not credit or kind not in TYPES:
        raise ValueError("Incomplete edition")
    content = digest("\n".join(t for _, t in rows).encode())
    with db:
        existing = db.execute("SELECT id,sha256 FROM editions WHERE id=? OR sha256=? OR content=? OR doi=?",
                              (key, sha, content, doi)).fetchone()
        if existing:
            if existing[0] == key and existing[1] != sha:
                raise ValueError("Changed edition requires review")
            return 0
        db.execute("""INSERT INTO editions(id,kind,title,source,licence,credit,sha256,content,doi,acquired_from)
                      VALUES(?,?,?,?,?,?,?,?,?,?)""",
                   (key, kind, title, source, licence, credit, sha, content, doi, origin))
        for loc, text in rows:
            pid = db.execute("INSERT INTO paragraphs(edition,locator,original) VALUES(?,?,?)",
                             (key, loc, text)).lastrowid
            db.execute("INSERT INTO words(rowid,normalized) VALUES(?,?)", (pid, fold(text)))
    return len(rows)


STOP = set("what when which about tell with from does this that have explain describe compare according please show give evidence research studies study sources source paper papers were into there their these they than your properties between".split())


TRANSLATIONS = {"हृदय": "heart", "रक्त": "blood", "त्वचा": "skin", "मधुमेह": "diabetes",
                "मस्तिष्क": "brain", "पोषण": "nutrition", "अस्थि": "bone", "फेफड़े": "lung",
                "जीवाणु": "bacteria", "पाचन": "digestion", "यकृत": "liver", "प्रतिरक्षा": "immunity"}
STOP.update("role help supported scientific hain batao samjhao kaise simple terms".split())


def search(path, question, limit=6):
    q = fold(question)
    terms = [w for w in re.findall("[a-z]{4,}", q) if w not in STOP]
    terms.extend(sorted(concepts(q)))
    terms.extend(term for word, term in TRANSLATIONS.items() if word in question)
    locator = re.search(r"\b(?:ah|ca|su)\.\d+\.\d+\.\d+[a-z]*\b", q)
    pmc = re.search(r"\bpmc[1-9]\d*\b", q)
    if not (terms or locator or pmc):
        return []
    # No raw user FTS operators. Match Sanskrit stems as prefixes.
    query = " OR ".join('"' + t + '"*' for t in list(dict.fromkeys(terms))[:10])
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        if locator or pmc:
            field = "p.locator" if locator else "e.id"
            rows = db.execute(f"""SELECT e.*,p.original,p.locator FROM paragraphs p
              JOIN editions e ON p.edition=e.id WHERE {field}=? COLLATE NOCASE
              ORDER BY p.id LIMIT 60""", ((locator or pmc).group(),)).fetchall()
        else:
            rows = db.execute("""SELECT e.*,p.original,p.locator FROM words
          JOIN paragraphs p ON p.id=words.rowid JOIN editions e ON p.edition=e.id
          WHERE words MATCH ? ORDER BY rank LIMIT 60""", (query,)).fetchall()
    finally:
        db.close()
    out, seen, counts = [], set(), {}
    for row in rows:
        key, text = row["id"], row["original"]
        if text in seen or counts.get(key, 0) >= 2 or len(text) < 16:
            continue
        if row["kind"] == "OPENSTAX" and (
                len(text.split()) < 8 or "://" in text or
                re.match(r"Visit this|Watch this|For further|Click here", text, re.I)):
            continue
        seen.add(text)
        counts[key] = counts.get(key, 0) + 1
        loc = row["locator"]
        out.append(dict(document_id=key, passage_id=f"open:{key}:{loc}",
                        source_identifier=loc, source_url=row["source"], source_file=row["title"],
                        text=text[:1400], source_type=row["kind"], evidence_type=TYPES[row["kind"]],
                        locator_kind="import_sequence" if "generated-" in loc else "edition",
                        licence_url=row["licence"], licence="CC " + row["licence"].rstrip("/").split("licenses/")[-1].replace("/", " ").upper(),
                        attribution=row["credit"]))
        if len(out) >= limit:
            break
    return out
