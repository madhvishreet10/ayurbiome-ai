import os
import unittest
from unittest.mock import patch, Mock
import r2_storage

ENV = {
    "R2_ACCESS_KEY_ID": "test-id",
    "R2_SECRET_ACCESS_KEY": "test-secret",
    "R2_ENDPOINT_URL": "https://" + "a"*32 + ".r2.cloudflarestorage.com",
    "R2_BUCKET": "ayurbiome-knowledge",
    "R2_REGION": "auto",
}

class R2Tests(unittest.TestCase):
    def test_valid(self):
        with patch.dict(os.environ, ENV, clear=True):
            self.assertEqual(r2_storage.configuration(), ENV)

    def test_missing(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(r2_storage.probe()["connected"])

    def test_wrong_endpoint(self):
        with patch.dict(os.environ, dict(ENV, R2_ENDPOINT_URL="https://example.com"), clear=True):
            with self.assertRaises(ValueError):
                r2_storage.configuration()

    def test_wrong_bucket(self):
        with patch.dict(os.environ, dict(ENV, R2_BUCKET="other"), clear=True):
            with self.assertRaises(ValueError):
                r2_storage.configuration()

    def test_probe(self):
        mock = Mock()
        with patch.dict(os.environ, ENV, clear=True), patch.object(r2_storage, "client", return_value=mock):
            self.assertEqual(r2_storage.probe(), {"connected":True,"write_verified":False})
            mock.list_objects_v2.assert_called_once_with(Bucket="ayurbiome-knowledge", MaxKeys=1)

    def test_failure(self):
        with patch.dict(os.environ, ENV, clear=True), patch.object(r2_storage, "client", side_effect=RuntimeError("secret")):
            self.assertEqual(r2_storage.probe(), {"connected":False,"write_verified":False})

if __name__ == "__main__":
    unittest.main()
