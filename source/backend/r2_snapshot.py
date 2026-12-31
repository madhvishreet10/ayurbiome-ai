"""Offline verification and operator-only R2 transfers. Never imported by the API."""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

from verify_library import check, digest

BUCKET = "ayurbiome-knowledge"


def client():
    from library_uploads import _s3

    if os.getenv("LIBRARY_S3_BUCKET") != BUCKET or not re.fullmatch(
        r"https://[a-f0-9]{32}(?:\.(?:eu|fedramp))?\.r2\.cloudflarestorage\.com/?",
        os.getenv("LIBRARY_S3_ENDPOINT_URL", ""),
    ):
        raise ValueError("Wrong bucket or endpoint")
    if not all(
        os.getenv(k)
        for k in ("LIBRARY_S3_ACCESS_KEY_ID", "LIBRARY_S3_SECRET_ACCESS_KEY")
    ):
        raise ValueError("Missing server bindings")
    return _s3()


def key(pin, name):
    if not re.fullmatch("[a-f0-9]{64}", pin):
        raise ValueError("Invalid manifest digest")
    return f"private/snapshots/{pin}/{name}"


def unpack(archive, manifest, pin, dest):
    if digest(manifest) != pin:
        raise ValueError("Manifest mismatch")
    expected = json.loads(manifest.read_bytes())
    if digest(archive) != expected["archive"]:
        raise ValueError("Archive mismatch")
    remaining = set(expected["files"])
    with tarfile.open(archive, "r:gz") as tar:
        for info in tar:
            if (
                not info.isfile()
                or info.name not in remaining
                or not re.fullmatch(
                    r"(?:library\.sqlite|permissions\.json|assets/[a-f0-9]{64}\.(?:xml|zip))",
                    info.name,
                )
            ):
                raise ValueError("Unexpected archive entry")
            remaining.remove(info.name)
            path = dest / info.name
            path.parent.mkdir(exist_ok=True, mode=0o700)
            with path.open("xb") as out:
                shutil.copyfileobj(tar.extractfile(info), out)
            if digest(path) != expected["files"][info.name]:
                raise ValueError("Member checksum mismatch")
    if remaining or check(dest) != expected["files"]:
        raise ValueError("Restored inventory mismatch")


def put_verified(s3, path, object_key):
    from botocore.exceptions import ClientError

    with path.open("rb") as data:
        try:
            s3.put_object(
                Bucket=BUCKET,
                Key=object_key,
                Body=data,
                IfNoneMatch="*",
                CacheControl="private, no-store",
            )
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
                raise
    stream = s3.get_object(Bucket=BUCKET, Key=object_key)["Body"]
    h = hashlib.sha256()
    try:
        for chunk in stream.iter_chunks(chunk_size=1024 * 1024):
            h.update(chunk)
    finally:
        stream.close()
    if h.hexdigest() != digest(path):
        raise ValueError("R2 read-back mismatch")


def transfer(mode, pin, destination=None, archive=None, manifest=None, s3=None):
    os.umask(0o077)
    archive_key = key(pin, "library.tar.gz")
    manifest_key = key(pin, "manifest.json")
    if destination and destination.exists():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(
        dir=destination.parent if destination else None
    ) as scratch:
        tmp = Path(scratch).resolve()
        if mode == "restore":
            s3 = s3 or client()
            manifest = tmp / "manifest.json"
            archive = tmp / "library.tar.gz"
            s3.download_file(BUCKET, manifest_key, str(manifest))
            if digest(manifest) != pin:
                raise ValueError("Untrusted manifest")
            s3.download_file(BUCKET, archive_key, str(archive))
        dest = tmp / "verified"
        dest.mkdir(mode=0o700)
        unpack(archive, manifest, pin, dest)
        if mode == "upload":
            s3 = s3 or client()
            put_verified(s3, archive, archive_key)
            put_verified(s3, manifest, manifest_key)
        elif mode in ("restore", "extract"):
            if destination.exists():
                raise FileExistsError(destination)
            dest.rename(destination)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["verify", "extract", "upload", "restore"])
    p.add_argument("pin", help="Trusted manifest SHA-256")
    p.add_argument("--archive", type=Path)
    p.add_argument("--manifest", type=Path)
    p.add_argument("--destination", type=Path)
    args = p.parse_args()
    if args.mode != "restore" and not (args.archive and args.manifest):
        p.error("Local archive and manifest required")
    if (args.mode in ("restore", "extract")) != bool(args.destination):
        p.error("Only extract and restore require a new destination")
    try:
        transfer(**vars(args))
    except Exception as exc:  # noqa: BLE001 - never log provider error bodies or credentials
        sys.exit(f"Snapshot operation failed ({type(exc).__name__})")
    print("Snapshot operation verified")


if __name__ == "__main__":
    main()
