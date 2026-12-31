import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from botocore.exceptions import ClientError
from botocore.response import StreamingBody

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
from library_inventory import reconcile
from r2_snapshot import BUCKET, client, put_verified, transfer


class OfflineBucket:
    def __init__(self):
        self.objects = {}

    def put_object(self, *, Bucket, Key, Body, IfNoneMatch, CacheControl):
        if (Bucket, IfNoneMatch, CacheControl) != (BUCKET, "*", "private, no-store"):
            raise AssertionError("Unsafe options")
        if Key in self.objects:
            raise ClientError(
                {"ResponseMetadata": {"HTTPStatusCode": 412}}, "PutObject"
            )
        self.objects[Key] = Body.read()

    def get_object(self, *, Bucket, Key):
        data = self.objects[Key]
        return {"Body": StreamingBody(io.BytesIO(data), len(data))}

    def download_file(self, bucket, key, path):
        if bucket != BUCKET:
            raise AssertionError(bucket)
        Path(path).write_bytes(self.objects[key])


class SnapshotTest(unittest.TestCase):
    def test_wrong_host(self):
        with (
            patch.dict(
                os.environ,
                {
                    "R2_BUCKET": BUCKET,
                    "R2_ENDPOINT_URL": "https://example.org",
                    "R2_ACCESS_KEY_ID": "test-id",
                    "R2_SECRET_ACCESS_KEY": "test-secret",
                    "R2_REGION": "auto",
                },
                clear=True,
            ),
            self.assertRaises(ValueError),
        ):
            client()

    def test_conditional_upload(self):
        store = OfflineBucket()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "object"
            path.write_bytes(b"original")
            put_verified(store, path, "sample")
            put_verified(store, path, "sample")
            path.write_bytes(b"replacement")
            with self.assertRaises(ValueError):
                put_verified(store, path, "sample")
            self.assertEqual(store.objects["sample"], b"original")

    def test_do_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(FileExistsError):
            transfer("restore", "a" * 64, Path(tmp), s3=OfflineBucket())

    def test_matches_within_and_across_exports(self):
        base = [{"document_id": "a", "title": "Text A", "doi": "10.1/Ab"}]
        other = [
            {"document_id": "b", "title": "Edition", "doi": "https://doi.org/10.1/ab"},
            {"document_id": "c", "title": "  EDITION  "},
        ]
        result = reconcile(base, other)
        self.assertEqual(result[0]["matches"]["doi"], ["a"])
        self.assertEqual(result[1]["matches"]["title"], ["incoming/b"])
