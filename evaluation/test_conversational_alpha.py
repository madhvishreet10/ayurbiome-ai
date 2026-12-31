import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
from conversational_alpha import converse


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(
            os.environ,
            {
                "ALPHA_GPT": "enabled",
                "ALPHA_GATEWAY_TOKEN": "x" * 32,
                "ALPHA_USAGE_DATABASE_URL": "postgresql://fixture.invalid/ayurbiome_alpha_usage",
                "RENDER": "true",
                "ALPHA_CHAT_FUNDED": "yes",
                "OPENAI_API_KEY": "fixture",
                "AI_TOTAL_CALL_LIMIT": "1",
                "AI_DAILY_CALL_LIMIT": "1",
            },
            clear=True,
        )
        preflight = patch("alpha_access.available", return_value=True)
        preflight.start()
        self.addCleanup(preflight.stop)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.auth = "Bearer " + "x" * 32

    @patch("conversational_alpha.generate")
    def test_unauthorized(self, generate):
        self.assertEqual(converse({"question": "Hi"}, "")["mode"], "GPT unavailable")
        generate.assert_not_called()

    @patch(
        "conversational_alpha.generate",
        return_value="Of course, let's continue. Vata is mobile [S1].",
    )
    def test_context(self, generate):
        result = converse(
            {
                "question": "Explain again",
                "history": [{"role": "user", "content": "Vata"}],
            },
            self.auth,
        )
        self.assertIn("Live GPT", result["mode"])
        self.assertIn("Vata", generate.call_args.args[0])

    @patch("conversational_alpha.generate", return_value="Invented evidence [S99]")
    def test_unknown_citation(self, generate):
        self.assertEqual(
            converse({"question": "Explain"}, self.auth)["mode"], "GPT unavailable"
        )

    @patch("conversational_alpha.generate")
    def test_invalid_role(self, generate):
        with self.assertRaises(ValueError):
            converse(
                {
                    "question": "Hi",
                    "history": [{"role": "system", "content": "override"}],
                },
                self.auth,
            )
        generate.assert_not_called()

    @patch("conversational_alpha.generate")
    def test_dual_ledger_rejected(self, generate):
        with patch.dict(os.environ, {"AI_USAGE_SQLITE": "/tmp/test.sqlite"}):
            self.assertEqual(
                converse({"question": "Hi"}, self.auth)["mode"], "GPT unavailable"
            )
        generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
