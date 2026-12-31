"""Check a derived library against the source snapshot, including passage identity."""

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

from institutional_sources import inspect_article
from verify_library import check


def audit(original, expanded):
    assets = check(expanded)
    db = sqlite3.connect((expanded / "library.sqlite").as_uri() + "?mode=ro", uri=True)
    db.execute(
        "ATTACH DATABASE ? AS original",
        ((original / "library.sqlite").as_uri() + "?mode=ro",),
    )
    for table, key in [
        ("library_document", "document_id"),
        ("library_section", "section_id"),
        ("library_passage", "passage_id"),
        ("library_asset", "asset_id"),
        ("collection", "document_id"),
    ]:
        cols = db.execute(f"PRAGMA main.table_info({table})").fetchall()
        mismatch = " OR ".join(f"a.{c[1]} IS NOT b.{c[1]}" for c in cols)
        if db.execute(
            f"SELECT 1 FROM original.{table} a LEFT JOIN main.{table} b USING({key}) WHERE {mismatch} LIMIT 1"
        ).fetchone():
            raise ValueError(f"Source row lost or modified in {table}")
    pending = json.loads((expanded / "permissions.json").read_text())
    if sorted(map(tuple, pending)) != sorted(
        db.execute(
            "SELECT title,source_url,rights_notes FROM library_document WHERE rights_status='METADATA_ONLY'"
        )
    ):
        raise ValueError("Permission register inconsistent")
    docs = 0
    for (
        ident,
        pmc,
        doi,
        key,
        lic,
    ) in (
        db.execute("""SELECT document_id,repository_handle,doi,object_store_key,licence_url
        FROM library_document JOIN library_asset USING(document_id)
        WHERE document_id NOT IN (SELECT document_id FROM original.library_document)""")
    ):
        raw = (expanded / key).read_bytes()
        if not pmc or not doi or assets[key] != ident:
            raise ValueError(key)
        observed, rows = inspect_article(raw, {"pmcid": pmc, "doi": doi})
        if observed != lic:
            raise ValueError(pmc)
        expected = [
            (loc, val, hashlib.sha256(val.encode()).hexdigest())
            for loc, val in rows
            if val
        ]
        actual = db.execute(
            """SELECT s.source_locator,p.text_content,p.content_sha256 FROM library_passage p
        JOIN library_section s USING(section_id) WHERE p.document_id=? ORDER BY p.passage_number""",
            (ident,),
        ).fetchall()
        if expected != actual:
            raise ValueError("Citation mapping mismatch: " + pmc)
        docs += 1
    print("Checked new paper mappings", docs)
    for query in [
        "SELECT category,count(DISTINCT document_id),count(*) FROM collection JOIN library_passage USING(document_id) GROUP BY category",
        "SELECT document_type,count(*) FROM library_document WHERE rights_status='METADATA_ONLY' AND document_id NOT IN (SELECT document_id FROM original.library_document) GROUP BY document_type",
        "SELECT licence_name,count(*) FROM library_document WHERE processing_status='INDEXED' AND document_id NOT IN (SELECT document_id FROM original.library_document) GROUP BY licence_name",
    ]:
        print(db.execute(query).fetchall())
    db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("expanded", type=Path)
    args = parser.parse_args()
    audit(args.original.resolve(), args.expanded.resolve())
