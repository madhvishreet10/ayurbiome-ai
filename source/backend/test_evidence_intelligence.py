import unittest
from evidence_intelligence import summarize_evidence

class EvidenceTests(unittest.TestCase):
    def test_association_not_efficacy(self):
        result = summarize_evidence([{"evidence_code": "DB_ASSOC", "source_file": "fixture.tsv"}])
        self.assertIsNone(result["clinical_efficacy_established"])
        self.assertEqual(result["certainty_grade"], "NOT_ASSESSED")
        self.assertEqual(result["missing_source_count"], 0)
        self.assertTrue(any("No explicitly human" in x for x in result["research_gaps"]))

    def test_human_not_automatically_proven(self):
        result = summarize_evidence([{"evidence_code": "HUMAN_EXP", "pmid": "fixture"}])
        self.assertIsNone(result["clinical_efficacy_established"])
        self.assertEqual(result["tiers"][0]["code"], "HUMAN_EXP")

    def test_unknown_and_missing(self):
        result = summarize_evidence([{}, {"evidence_code": "UNREVIEWED"}])
        self.assertEqual(result["tiers"][0]["count"], 2)
        self.assertEqual(result["missing_source_count"], 2)

    def test_empty(self):
        self.assertEqual(summarize_evidence([])["record_count"], 0)

if __name__ == "__main__":
    unittest.main()
