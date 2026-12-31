"""Generate aggregate counts and a private identifier inventory. Compare exports read-only."""

import argparse
import json
import os
import sqlite3
import unicodedata
from pathlib import Path


def identities(row):
    for field in (
        "canonical_sha256",
        "doi",
        "pmid",
        "repository_handle",
        "source_url",
        "title",
    ):
        value = str(row.get(field) or "").strip()
        if not value:
            continue
        if field == "doi":
            value = (
                value.casefold()
                .removeprefix("https://doi.org/")
                .removeprefix("doi:")
                .strip()
            )
        elif field == "title":
            value = " ".join(unicodedata.normalize("NFKC", value).casefold().split())
        elif field == "canonical_sha256":
            value = value.lower()
        yield field, value


def reconcile(current, incoming):
    seen = {}
    for row in current:
        for key in identities(row):
            seen.setdefault(key, set()).add(row["document_id"])
    result = []
    for row in incoming:
        matches = {key[0]: sorted(seen[key]) for key in identities(row) if key in seen}
        if not row.get("document_id") or not row.get("title"):
            raise ValueError("Missing incoming identifier or title")
        result.append(
            {
                "id": row["document_id"],
                "matches": matches,
                "status": "review" if matches else "unmatched",
            }
        )
        for key in identities(row):
            seen.setdefault(key, set()).add("incoming/" + row["document_id"])
    return result


def inventory(folder):
    db = sqlite3.connect(
        (folder.resolve() / "library.sqlite").as_uri() + "?mode=ro", uri=True
    )
    db.row_factory = sqlite3.Row
    try:
        rows = [
            dict(r)
            for r in db.execute("""SELECT d.document_id,title,doi,pmid,repository_handle,
            source_url,licence_name,rights_status,processing_status,canonical_sha256,category,
            coalesce(n,0) passages FROM library_document d LEFT JOIN collection USING(document_id)
            LEFT JOIN (SELECT document_id,count(*) n FROM library_passage GROUP BY document_id)
            USING(document_id) ORDER BY d.document_id""")
        ]
    finally:
        db.close()
    summary = {}
    for row in rows:
        category = row["category"] or "Metadata only"
        counts = summary.setdefault(category, {"sources": 0, "passages": 0})
        counts["sources"] += 1
        counts["passages"] += row["passages"]
    return rows, summary


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("private_output", type=Path)
    p.add_argument("--compare", type=Path)
    a = p.parse_args()
    rows, summary = inventory(a.folder)
    output = reconcile(rows, json.loads(a.compare.read_text())) if a.compare else rows
    with a.private_output.open("x") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, sort_keys=True, indent=2))
