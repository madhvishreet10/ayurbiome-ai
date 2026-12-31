"""Verify a local staging library, including restore integrity and citation search."""

import hashlib
import json
import os
import sqlite3
import sys
import tarfile
import tempfile
from pathlib import Path


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def check(folder):
    db = sqlite3.connect((folder / "library.sqlite").as_uri() + "?mode=ro", uri=True)
    if (
        db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
        or db.execute("PRAGMA foreign_key_check").fetchall()
    ):
        raise ValueError("SQLite integrity failure")
    missing = db.execute("""SELECT d.title FROM library_document d WHERE
        (processing_status='INDEXED' AND (licence_url IS NULL OR source_url IS NULL OR
        NOT EXISTS(SELECT 1 FROM library_asset a WHERE a.document_id=d.document_id) OR
        NOT EXISTS(SELECT 1 FROM library_passage p WHERE p.document_id=d.document_id))) OR
        (rights_status='METADATA_ONLY' AND (EXISTS(SELECT 1 FROM library_asset a WHERE a.document_id=d.document_id)
        OR EXISTS(SELECT 1 FROM library_passage p WHERE p.document_id=d.document_id)))""").fetchall()
    if missing:
        raise ValueError(missing)
    assets = {}
    for key, sha in db.execute("SELECT object_store_key,sha256 FROM library_asset"):
        path = folder / key
        if path.resolve().parent != folder / "assets" or digest(path) != sha:
            raise ValueError(key)
        assets[key] = sha
    if set(assets) != {
        str(p.relative_to(folder)) for p in (folder / "assets").iterdir()
    }:
        raise ValueError("Unregistered assets")
    for term in ("inflammation", "pharmacology", "microbiome", "reproducible", "vāta"):
        result = db.execute(
            """SELECT title,source_locator FROM search
           JOIN library_passage p ON p.rowid=search.rowid
           JOIN library_section s USING(section_id)
           JOIN library_document d ON d.document_id=p.document_id
           WHERE search MATCH ? AND source_locator IS NOT NULL LIMIT 1""",
            (term,),
        ).fetchone()
        if not result:
            raise ValueError(term)
    if not db.execute("""SELECT 1 FROM library_section s JOIN library_passage p USING(section_id)
          WHERE s.source_locator='Ah.1.1.011a' AND p.text_content LIKE '%rūkṣo%'""").fetchone():
        raise ValueError("Missing benchmark verse")
    print(
        len(assets),
        "assets;",
        db.execute("SELECT count(*) FROM library_passage").fetchone()[0],
        "passages",
    )
    db.close()
    return {
        **assets,
        **{
            name: digest(folder / name)
            for name in ("permissions.json", "library.sqlite")
        },
    }


def backup(folder, target):
    os.umask(0o077)
    manifest = check(folder)
    with tarfile.open(target, "x:gz", compresslevel=1) as tar:
        for name in manifest:
            tar.add(folder / name, arcname=name, recursive=False)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        with tarfile.open(target, "r:gz") as tar:
            tar.extractall(temp, filter="data")
        if manifest != check(Path(temp)):
            raise ValueError("Restored data differs")
    with target.with_suffix(".sha256.json").open("x") as handle:
        json.dump({"archive": digest(target), "files": manifest}, handle, indent=2)
    print("Verified", target, digest(target))


if __name__ == "__main__":
    backup(*[Path(p).resolve() for p in sys.argv[1:]])
