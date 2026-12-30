import unittest
from citation_authenticity import validate_provenance

class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [
            {"source_id":"S1","original_passage":"रूक्षो लघुः शीतः"},
            {"source_id":"S2","original_passage":"अन्य पाठ"}]
    def test_exact_quote(self):
        self.assertTrue(validate_provenance('“रूक्षो लघुः” [S1]', self.catalog))
    def test_wrong_source(self):
        self.assertFalse(validate_provenance('“रूक्षो लघुः” [S2]', self.catalog))
    def test_invented_quote(self):
        self.assertFalse(validate_provenance('“invented” [S1]', self.catalog))
    def test_unknown_id(self):
        self.assertFalse(validate_provenance('Claim [S99]', self.catalog))
    def test_duplicate_id(self):
        self.assertFalse(validate_provenance('Claim [S1]', self.catalog+self.catalog))
    def test_hidden_character(self):
        self.assertFalse(validate_provenance('Claim \u202e[S1]', self.catalog))
    def test_unattached_quote(self):
        self.assertFalse(validate_provenance('“रूक्षो लघुः” other claim [S1]', self.catalog))
    def test_whitespace(self):
        self.assertTrue(validate_provenance('“रूक्षो  लघुः” [S1]', self.catalog))

if __name__ == "__main__":
    unittest.main()
