"""Operator-only R2 round trip. Defaults to offline verification."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

from combined_retrieval import run
from r2_snapshot import BUCKET, client, digest, key, transfer

PREFIX = "ayurbiome-institutional.tar"
REQUIRED = (
    "R2_ACCESS_KEY_ID",
    "R2_SECRET_ACCESS_KEY",
    "R2_ENDPOINT_URL",
    "R2_BUCKET",
    "R2_REGION",
)


def verify_index(folder):
    # The FTS5 external-content integrity command requires write access.
    # Only run on an isolated restoration, rolling back the check.
    db_path = folder / "library.sqlite"
    before = digest(db_path)
    with closing(
        sqlite3.connect(db_path.resolve().as_uri() + "?mode=rw", uri=True)
    ) as db:
        counts = db.execute("""SELECT count(DISTINCT document_id),count(*),
            (SELECT count(*) FROM library_document WHERE rights_status='METADATA_ONLY')
            FROM library_passage""").fetchone()
        if (
            counts != (1314, 313541, 662)
            or len(json.loads((folder / "permissions.json").read_bytes())) != 662
        ):
            raise ValueError("Inventory mismatch")
        db.execute("BEGIN")
        db.execute("INSERT INTO search(search,rank) VALUES('integrity-check',1)")
        db.rollback()
    if before != digest(db_path):
        raise ValueError("Restored database changed")
    print("FTS5 verified against all passages, inventory", counts, flush=True)
    run(folder)


def roundtrip(folder, pin, upload=False, s3=None):
    archive = folder / (PREFIX + ".gz")
    manifest = folder / (PREFIX + ".sha256.json")
    if (
        digest(manifest) != pin
        or digest(archive) != json.loads(manifest.read_bytes())["archive"]
    ):
        raise ValueError("Checksum mismatch")
    with tempfile.TemporaryDirectory() as work:
        local = Path(work) / "local"
        transfer("extract", pin, destination=local, archive=archive, manifest=manifest)
        verify_index(local)
        if not upload:
            return
        bucket = s3 or client()
        bucket.list_objects_v2(Bucket=BUCKET, Prefix=key(pin, ""), MaxKeys=1)
        print("Authenticated bucket probe passed", flush=True)
        transfer("upload", pin, archive=archive, manifest=manifest, s3=bucket)
        restored = Path(work) / "download"
        transfer("restore", pin, destination=restored, s3=bucket)
        verify_index(restored)
        if (
            digest(manifest) != pin
            or digest(archive) != json.loads(manifest.read_bytes())["archive"]
        ):
            raise ValueError("Local files changed")
        return [key(pin, name) for name in ("library.tar.gz", "manifest.json")]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("pin", help="Independently trusted manifest SHA-256")
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    if args.upload:
        missing = [name for name in REQUIRED if not os.getenv(name)]
        if missing:
            parser.error("Unavailable bindings: " + ", ".join(missing))
    try:
        for name in roundtrip(args.folder, args.pin, args.upload) or []:
            print("Verified s3://" + BUCKET + "/" + name)
    except Exception as exc:
        sys.exit("Verification stopped (" + type(exc).__name__ + ")")
