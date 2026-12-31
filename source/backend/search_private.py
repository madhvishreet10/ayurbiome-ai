"""Read-only search of the staged library. No network or application configuration."""

import argparse
import json
import sqlite3
from pathlib import Path


def search(folder, phrase, limit=5):
    if not phrase.strip():
        raise ValueError("Enter a phrase")
    query = '"' + phrase.replace('"', '""') + '"'
    db = sqlite3.connect(
        (folder.resolve() / "library.sqlite").as_uri() + "?mode=ro", uri=True
    )
    db.row_factory = sqlite3.Row
    try:
        return [
            dict(row)
            for row in db.execute(
                """
            SELECT d.title,d.doi,d.source_url,s.source_locator,d.licence_name,
                   snippet(search,0,'[',']','…',32) AS excerpt, p.passage_id
              FROM search JOIN library_passage p ON p.rowid=search.rowid
              JOIN library_section s ON s.section_id=p.section_id
              JOIN library_document d ON d.document_id=p.document_id
             WHERE search MATCH ? AND d.processing_status='INDEXED'
               AND d.rights_status='OPEN_ACCESS_REUSE_ALLOWED'
             ORDER BY rank LIMIT ?""",
                (query, max(1, min(limit, 100))),
            )
        ]
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("phrase")
    args = parser.parse_args()
    print(json.dumps(search(args.folder, args.phrase), ensure_ascii=False, indent=2))
