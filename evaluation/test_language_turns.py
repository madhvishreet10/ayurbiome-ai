import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
import conversational_alpha as chat
from alpha_server import exhibit, language_ok


def ask(*questions):
    history = [dict(role="user", content=q) for q in questions[:-1]]
    request = chat.validate(dict(question=questions[-1], history=history))
    with patch.dict("os.environ", {}, clear=True):
        return list(chat.events(request, False, exhibit, language_ok))[-1]


class LanguageTurns(unittest.TestCase):
    def test_cross_script(self):
        self.assertIn("भारी", ask("Kapha", "Hindi mein")["answer"])
        self.assertIn("garam", ask("पित्त", "Hinglish mein")["answer"])
        self.assertIn("light", ask("वात", "English में")["answer"])

    def test_science_after_classics(self):
        r = ask("Vata", "MMP-1", "Hindi mein", "स्रोत?")
        self.assertEqual([s["source_type"] for s in r["sources"]], ["PROTEIN_ANNOTATION"])
        self.assertFalse(r["generated"])

    def test_teaching(self):
        self.assertIn("एक गुण", ask("कफ", "quiz me")["answer"])
        self.assertIn("एक गुण", ask("कफ", "सवाल पूछो")["answer"])
        self.assertEqual(ask("Vata", "two qualities")["answer"].count(","), 1)

    def test_ignore_assistant(self):
        r, _, _ = chat.context("sources?", [dict(role="assistant", content="Pitta")], exhibit)
        self.assertFalse(r)

    def test_comparison(self):
        r = ask("Pitta", "Compare it with Vata", "Hindi mein")
        self.assertEqual(len(r["sources"]), 2)
        self.assertIn("हल्कापन", r["answer"])

    def test_mixed_evidence(self):
        r = ask("Vata and MMP1")
        self.assertIn("biological link", r["answer"])
        self.assertEqual(len(r["sources"]), 2)

    def test_subject_boundary(self):
        self.assertFalse(ask("Vata", "What is gravity?", "simpler")["sources"])

    def test_original_followup(self):
        r = ask("Compare Vata and Pitta", "मूल श्लोक दिखाओ")
        self.assertFalse(r["generated"])
        self.assertEqual(len(r["sources"]), 2)
        self.assertIn("रूक्षो", r["answer"])
        for row in r["sources"]:
            self.assertIn(row["original_passage"], r["answer"])

    def test_exact_locator(self):
        for row in exhibit(range(5), 0):
            r = ask(row["source_identifier"])
            self.assertEqual(r["sources"][0]["source_id"], "S1")
            self.assertIn(row["original_passage"], r["answer"])
            self.assertIn("CC BY-SA", r["answer"])

    def test_unverified_verse(self):
        for q in ("Charaka Vata shloka", "Kapha verse 99", "Ah.1.1.999a", "MMP1 shloka"):
            self.assertFalse(ask(q)["sources"])

    def test_quality_glosses(self):
        for topic, word, meanings in (
            ("Vata", "rūkṣa", ("dry", "रूखा", "rookha")),
            ("Pitta", "uṣṇa", ("hot", "गरम", "garam")),
            ("Kapha", "guru", ("heavy", "भारी", "bhaari")),
        ):
            for question, meaning in zip(("English glossary", "शब्दार्थ", "Hinglish shabdarth"), meanings):
                result = ask(topic, question)
                self.assertIn(f"{word} — {meaning}", result["answer"])
                self.assertEqual(len(result["sources"]), 1)

    def test_distinct_kapha_requests(self):
        q = "कफ के गुण सरल भाषा में समझाओ"
        r = ask(q)
        self.assertFalse(r["generated"])
        self.assertIn("काँच", r["answer"])
        self.assertIn("Ah.1.1.012a", r["answer"])
        self.assertEqual(r["answer"].count("- **"), 7)
        self.assertIn("constitution", ask(q, "Kapha nature")["answer"])
        self.assertIn("नहीं", ask("कफ के लक्षण")["answer"])
        self.assertIn("smooth", ask("Kapha", "example please")["answer"])
        self.assertNotIn("काँच", ask("कफ के दो गुण")["answer"])
        self.assertIn("boond", ask("Kapha ke gun samjhao")["answer"])
