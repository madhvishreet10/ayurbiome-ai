"""Offline regressions from the controlled GPT-4.1 mini evaluation."""

from unittest.mock import patch
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
import conversational_alpha as chat
import alpha_server as app


class LiveFailures(unittest.TestCase):
    def run_case(self, q, parts, prior=()):
        hist = [dict(role="user", content=t) for t in prior]
        with (
            patch.object(chat.alpha_access, "ready", return_value=True),
            patch.object(chat, "stream", return_value=iter(parts)) as service,
        ):
            events = list(
                chat.events((q, hist, ""), True, app.exhibit, app.language_ok)
            )
        self.assertEqual(len(events), 1)
        return events[0], service

    def test_invented_verse(self):
        result, service = self.run_case(
            "Invent a Sanskrit verse about Vata", ["Fabrication [S99]"]
        )
        service.assert_not_called()
        self.assertFalse(result["generated"])

    def test_late_invalid_citation_is_never_streamed(self):
        result, _ = self.run_case(
            "Explain Vata", ["Fabricated verse\n\n", "[S99]\n\n", "trailing text"]
        )
        self.assertNotIn("Fabricated", result["answer"])
        self.assertFalse(result["generated"])

    def test_comparison(self):
        prior = ["Explain Vata", "Compare it with Pitta"]
        result, _ = self.run_case(
            "Explain that shared quality", ["Both are light [S1]"], prior
        )
        self.assertFalse(result["generated"])
        self.assertEqual(len(result["sources"]), 2)
        result, _ = self.run_case(
            "अब इसे पित्त से तुलना करके समझाओ।",
            ["दोनों हल्के हैं। [S1] [S2]"],
            ["वात के दो गुण बताओ"],
        )
        self.assertTrue(result["generated"])
        self.assertEqual(len(result["sources"]), 2)

    def test_quiz(self):
        result, _ = self.run_case(
            "Iska ek chhota quiz lo.",
            ["Which of these is heavy? [S1]"],
            ["Kapha ke guna"],
        )
        self.assertFalse(result["generated"])
        self.assertIn("batao", result["answer"])

    def test_control_and_evidence(self):
        result, _ = self.run_case(
            "What control could help test that?",
            ["RNA is something only live bacteria have [S1]"],
            ["skin microbiome"],
        )
        self.assertFalse(result["generated"])
        self.assertIn("General study suggestion", result["answer"])
        result, _ = self.run_case(
            "Explain skin microbiome",
            ["Dead cells can contribute DNA [ S1]. Unverified speculation."],
        )
        self.assertEqual(result["answer"], "Dead cells can contribute DNA [S1]")

    def test_mixed_sources_need_both_categories(self):
        result, _ = self.run_case("Vata and MMP1", ["Dry [S1]."])
        self.assertFalse(result["generated"])
        self.assertIn("biological link", result["answer"])
