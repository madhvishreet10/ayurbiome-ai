"""Offline regressions. No credentials or model requests."""
import unittest

from conversation_cases import CASES, REFS, exercise
from conversation import checked_answer, language_hint, missing_evidence_reply, retrieval_query


class ConversationTests(unittest.TestCase):
    def test_multilingual_sources(self):
        for case in CASES:
            ref = REFS[case["benchmark_id"]]
            for lang, question in case["variants"].items():
                with self.subTest(question=question):
                    expected = {"hi": "Hindi", "en": "English", "hinglish": "Hinglish"}[lang]
                    self.assertIn(expected, language_hint(question))
                    answer = exercise(lambda prompt: "Explanation [S1]", question + " (original verse)", [])
                    self.assertIn(ref["locator"], answer)
                    self.assertTrue(answer.endswith(ref["passage"]))

    def test_followup_and_switch(self):
        history = [dict(role="user", content="Vata qualities"),
                   dict(role="assistant", content="Pitta [S99]"),
                   dict(role="user", content="Use English please")]
        query = retrieval_query("Can you give me an example of those in plain words?", history)
        self.assertIn("Vata", query)
        self.assertNotIn("Pitta", query)
        self.assertEqual(retrieval_query("Now explain Pitta", history), "Now explain Pitta")

    def test_comparison(self):
        result = exercise(lambda prompt: "Light [S1] [S2]", "Compare Vata and Pitta", [])
        self.assertIn("Ah.1.1.011a", result)
        self.assertIn("Ah.1.1.011c", result)

    def test_invalid_sources(self):
        for answer in ("[S99]", "S1", "[S1, S2]", "Ah.9.9.999 [S1]", "uncited", ""):
            self.assertIsNone(checked_answer(answer, [{"source_id":"S1"}], "Vata qualities"))

    def test_no_evidence(self):
        self.assertIsNone(missing_evidence_reply("Hi!"))
        self.assertIn("स्रोत", missing_evidence_reply("वात क्या है?"))
        self.assertIn("nahi", missing_evidence_reply("Pitta kya hai?"))
        self.assertIsNone(checked_answer("Made up [S99]", [], "Hello"))

    def test_editorial_context(self):
        def generate(prompt):
            self.assertIn("Seven modifies dūṣyā", prompt)
            self.assertNotIn("strong-smelling", prompt)
            return "Three examples [S1]"
        exercise(generate, "Which malas?", [])

    def test_api_retries_invalid_citation(self):
        from io import BytesIO
        import json
        from unittest.mock import Mock, patch
        import research_api as api

        ref = REFS["AB-001"]
        record = dict(source_identifier=ref["locator"], source_file=ref["edition"],
                      text=ref["passage"], licence="fixture", attribution="SARIT")
        body = json.dumps({"question":"Give the original verse for Vata qualities"}).encode()
        handler = Mock(path="/api/ask", headers={"Content-Length":str(len(body))},
                       rfile=BytesIO(body))
        with (patch.object(api, "connect"),
              patch.object(api, "search_records", return_value={}),
              patch.object(api, "gap_report", return_value={}),
              patch.object(api, "rows", return_value=[]),
              patch("classical_retrieval.retrieve", return_value=[record]),
              patch.object(api, "ask_gemini", side_effect=["Dry [S99]", "Dry [S1]"]) as model):
            api.Handler.do_POST(handler)
        self.assertEqual(model.call_count, 2)
        result, = handler.send_json.call_args.args
        self.assertTrue(result["answer"].endswith(ref["passage"]))
        self.assertNotIn("S99", result["answer"])

    def test_implicit_comparison_and_original(self):
        history = [dict(role="user", content="Explain Vata qualities")]
        for question in ("Compare it with Pitta", "इसकी तुलना पित्त से करें", "Original verse please"):
            self.assertIn("Vata", retrieval_query(question, history))
        self.assertEqual(retrieval_query("Explain Pitta", history), "Explain Pitta")

    def test_quiz_stays_on_cited_subject(self):
        catalog = [dict(source_id="S1", source_identifier="Ah.1.1.011a")]
        question = "Quiz me on those in English"
        self.assertIsNone(checked_answer("What do Vata and Pitta share? [S1]", catalog, question))
        self.assertIsNone(checked_answer("Name one Vata quality?", catalog, question))
        self.assertTrue(checked_answer("Which Vata quality means light? [S1]", catalog, question))

    def test_kapha_gloss(self):
        catalog = [dict(source_id="S1", source_identifier="Ah.1.1.012a")]
        self.assertIsNone(checked_answer("मृदु (चिपचिपा) [S1]", catalog, "कफ के गुण?"))
