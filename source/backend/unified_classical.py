"""Read-only classical retrieval from an explicitly configured restored library."""
import os
import re
import sqlite3
from pathlib import Path
from classical_retrieval import concept_groups

def postgres_retrieve(question, limit=12):
    from classical_retrieval import retrieve
    return retrieve(question, limit)

def snapshot_retrieve(folder, question, limit=12):
    limit = max(1, min(int(limit), 24))
    groups = concept_groups(question[:500])
    terms = sorted({v for g in groups for v in g if len(v)>=3})[:64]
    locators = re.findall(r"\b(?:ca|su|ah)\.\d+\.\d+\.\d+[a-z]*", question.lower())
    for concept, locator in (("vata","ah.1.1.011a"),("pitta","ah.1.1.011c"),("kapha","ah.1.1.012a")):
        if any("guna" in g for g in groups) and any(concept in g for g in groups):
            locators.append(locator)
    if not terms and not locators:
        return []
    path = Path(folder).resolve() / "library.sqlite"
    db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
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
        rows = []
        for loc in dict.fromkeys(locators):
            rows.extend(db.execute(base+" WHERE "+gate+" AND lower(s.source_locator)=? LIMIT ?",(loc,limit)).fetchall())
        if terms:
            query = " OR ".join('"'+v.replace('"','""')+'"' for v in terms)
            rows.extend(db.execute(base+" JOIN search ON search.rowid=p.rowid WHERE "+gate+" AND search MATCH ? ORDER BY rank LIMIT ?",(query,limit*3)).fetchall())
        out, seen = [], set()
        for row in rows:
            r = dict(row)
            key = (r["source_file"],r["source_identifier"],r["text"])
            if key in seen: continue
            seen.add(key)
            r.update(evidence_type="CLASSICAL_STATEMENT",retrieval="restored_snapshot_fts")
            out.append(r)
            if len(out)>=limit: break
        return out
    finally:
        db.close()

def retrieve(question, limit=12):
    folder = os.getenv("AYURBIOME_RESTORED_LIBRARY")
    if folder:
        if not Path(folder).is_absolute():
            raise ValueError("Restored library path must be absolute")
        return snapshot_retrieve(folder, question, limit)
    return postgres_retrieve(question, limit)
