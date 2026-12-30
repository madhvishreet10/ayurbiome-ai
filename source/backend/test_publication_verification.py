import unittest
from publication_verification import verify_publication

class PublicationTests(unittest.TestCase):
    def test_match(self):
        r=verify_publication("10.1234/test","123",lambda _:{"resultList":{"result":[{"doi":"10.1234/TEST","id":"123","source":"MED"}]}})
        self.assertEqual(r["publication_identity"],"METADATA_MATCH")
        self.assertEqual(r["claim_support"],"NOT_ASSESSED")
    def test_wrong_id(self):
        r=verify_publication(pmid="123",fetch=lambda _:{"resultList":{"result":[{"id":"124","source":"MED"}]}})
        self.assertEqual(r["publication_identity"],"NOT_FOUND")
    def test_invalid(self):
        self.assertEqual(verify_publication(pmid="abc")["publication_identity"],"INVALID_IDENTIFIER")
    def test_unavailable(self):
        self.assertEqual(verify_publication(pmid="123",fetch=lambda _: {})["publication_identity"],"LOOKUP_UNAVAILABLE")
