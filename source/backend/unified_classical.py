"""Read-only classical retrieval from an explicitly configured restored library."""

import os
import re
import sqlite3
from pathlib import Path
from classical_retrieval import concept_groups


def postgres_retrieve(question, limit=12):
    from classical_retrieval import retrieve

    return retrieve(question, limit)


def snapshot_retrieve(folder, question, limit=12, *, public=False):
    limit = max(1, min(int(limit), 24))
    groups = concept_groups(question[:500])
    terms = sorted({v for g in groups for v in g if len(v) >= 3})[:64]
    locators = re.findall(r"\b(?:ca|su|ah)\.\d+\.\d+\.\d+[a-z]*", question.lower())
    for concept, locator in (
        ("vata", "ah.1.1.011a"),
        ("pitta", "ah.1.1.011c"),
        ("kapha", "ah.1.1.012a"),
    ):
        if any("guna" in g for g in groups) and any(concept in g for g in groups):
            locators.append(locator)
    if not terms and not locators:
        return []
    path = Path(folder).resolve() / "library.sqlite"
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA query_only=ON")
        base = """SELECT p.text_content AS text,s.source_locator AS source_identifier,
          d.title AS source_file,d.source_url,d.licence_name AS licence,
          d.licence_url,d.rights_notes AS attribution
          FROM library_passage p JOIN library_section s ON s.section_id=p.section_id
          JOIN library_document d ON d.document_id=p.document_id """
        gate = """ d.processing_status='INDEXED' AND d.rights_status='OPEN_ACCESS_REUSE_ALLOWED'
          AND d.document_type='CLASSICAL_TEXT' AND length(trim(s.source_locator))>0
          AND length(trim(d.source_url))>0 AND length(trim(d.licence_url))>0 """
        if public:
            gate += " AND d.access_scope='PUBLIC' "
        rows = []
        for loc in dict.fromkeys(locators):
            rows.extend(
                db.execute(
                    base + " WHERE " + gate + " AND lower(s.source_locator)=? LIMIT ?",
                    (loc, limit),
                ).fetchall()
            )
        if terms:
            query = " OR ".join('"' + v.replace('"', '""') + '"' for v in terms)
            rows.extend(
                db.execute(
                    base
                    + " JOIN search ON search.rowid=p.rowid WHERE "
                    + gate
                    + " AND search MATCH ? ORDER BY rank LIMIT ?",
                    (query, limit * 3),
                ).fetchall()
            )
        out, seen = [], set()
        for row in rows:
            r = dict(row)
            key = (r["source_file"], r["source_identifier"], r["text"])
            if key in seen:
                continue
            seen.add(key)
            r.update(
                evidence_type="CLASSICAL_STATEMENT", retrieval="restored_snapshot_fts"
            )
            out.append(r)
            if len(out) >= limit:
                break
        return out
    finally:
        db.close()


def retrieve(question, limit=12, *, public=False):
    folder = os.getenv("AYURBIOME_RESTORED_LIBRARY")
    if folder:
        if not Path(folder).is_absolute():
            raise ValueError("Restored library path must be absolute")
        return snapshot_retrieve(folder, question, limit, public=public)
    return [] if public else postgres_retrieve(question, limit)


def public_science(question):
    """Only explicitly published, reusable DOI records from a separate restored index."""
    folder = os.getenv("AYURBIOME_RESTORED_LIBRARY")
    if not folder or not Path(folder).is_absolute():
        return []
    from contextlib import closing

    words = re.findall(r"[a-zA-Z]{4,}", question.lower())
    terms = [
        w
        for w in words
        if w
        not in {
            "what",
            "does",
            "about",
            "explain",
            "show",
            "research",
            "study",
            "studies",
            "evidence",
            "from",
            "please",
            "tell",
            "there",
            "this",
            "that",
            "with",
            "find",
            "which",
            "have",
            "compare",
            "would",
            "should",
            "paper",
            "papers",
        }
    ]
    if not terms:
        return []
    match = " AND ".join('"' + term + '"' for term in terms[:5])
    path = Path(folder).resolve() / "library.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        hits = db.execute(
            """SELECT d.title,d.doi,s.source_locator,d.licence_name,d.licence_url,
                d.document_type,substr(p.text_content,1,900)
            FROM search JOIN library_passage p ON p.rowid=search.rowid
            JOIN library_document d ON d.document_id=p.document_id
            JOIN library_section s ON s.section_id=p.section_id
            WHERE search MATCH ? AND d.access_scope='PUBLIC'
            AND d.rights_status='OPEN_ACCESS_REUSE_ALLOWED' AND d.processing_status='INDEXED'
            AND d.document_type IN ('JOURNAL_ARTICLE','REVIEW') AND length(s.source_locator)>0
            AND d.licence_name IN ('CC BY 4.0','CC BY 3.0') AND d.licence_url LIKE 'https://%'
            AND d.doi LIKE '10.%/%' ORDER BY rank LIMIT 8""",
            (match,),
        )
        rows = []
        seen = set()
        for title, doi, loc, lic, url, kind, text in hits:
            if doi in seen:
                continue
            seen.add(doi)
            rows.append(
                dict(
                    source_id=f"S{len(rows) + 1}",
                    source_name=title,
                    source_identifier=loc,
                    source_type=kind,
                    original_passage=text,
                    citation_or_url="https://doi.org/" + doi,
                    licence_url=url,
                    attribution=title + " · " + lic + " · excerpt",
                    study_note=title,
                )
            )
            if len(rows) == 2:
                break
        return rows
