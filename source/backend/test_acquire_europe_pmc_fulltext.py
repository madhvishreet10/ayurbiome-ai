import unittest
from acquire_europe_pmc_fulltext import acquire

def fixture(license_url="https://creativecommons.org/licenses/by/4.0/", ident="123"):
    return f'''<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta><article-id pub-id-type="pmc">{ident}</article-id><title-group><article-title>Test article</article-title></title-group><permissions><license xlink:href="{license_url}"/></permissions></article-meta></front><body><p>Test paragraph.</p></body></article>'''.encode()

class AcquisitionTests(unittest.TestCase):
    def test_eligible(self):
        result = acquire("PMC123", lambda _: fixture())
        self.assertEqual(result["passages"][0]["text"], "Test paragraph.")
        self.assertEqual(result["status"], "ACQUIRED_REVIEW_REQUIRED")
    def test_noncommercial(self):
        with self.assertRaises(ValueError):
            acquire("PMC123", lambda _: fixture("https://creativecommons.org/licenses/by-nc/4.0/"))
    def test_identity(self):
        with self.assertRaises(ValueError):
            acquire("PMC123", lambda _: fixture(ident="456"))
    def test_invalid_id(self):
        with self.assertRaises(ValueError):
            acquire("../bad", lambda _: fixture())

if __name__ == "__main__":
    unittest.main()
