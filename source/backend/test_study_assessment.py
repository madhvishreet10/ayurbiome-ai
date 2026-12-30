import unittest
from study_assessment import assess_studies

def fixture(id, direction="BENEFIT", **changes):
    return dict({"study_id": id, "source_locator": "fixture", "reviewer_id": "test",
                 "population": "adult", "intervention": "A", "comparator": "B",
                 "outcome": "X", "timepoint": "8 weeks", "limitations": "synthetic",
                 "review_status": "VERIFIED", "design": "RCT", "direction": direction}, **changes)

class StudyTests(unittest.TestCase):
    def test_metadata_excluded(self):
        self.assertEqual(assess_studies([{"study_id": "1"}])["excluded_study_ids"], ["1"])
    def test_disagreement(self):
        self.assertTrue(assess_studies([fixture("1"), fixture("2", "HARM")])["comparisons"][0]["potential_disagreement"])
    def test_different_outcomes(self):
        self.assertEqual(len(assess_studies([fixture("1"), fixture("2", outcome="Y")])["comparisons"]), 2)
    def test_duplicate(self):
        result = assess_studies([fixture("1"), fixture("1", "HARM")])["comparisons"][0]
        self.assertEqual(result["study_count"], 1)
        self.assertTrue(result["inconsistent_duplicate"])
        self.assertFalse(result["potential_disagreement"])
