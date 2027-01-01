import io
import json
import unittest
from unittest.mock import patch

import conversation
import research_api as api


class ConversationTests(unittest.TestCase):
    def ask(self, **payload):
        handler = object.__new__(api.Handler)
        handler.path = "/api/ask"
        raw = json.dumps(payload, ensure_ascii=False).encode()
        handler.headers = {"Content-Length": str(len(raw))}
        handler.rfile = io.BytesIO(raw)
        handler.send_json = lambda body, status=200: body
        return handler.do_POST()

    def test_greetings_without_evidence_or_provider(self):
        with patch.object(api, "connect") as connect:
            for greeting, language in zip(("Hello!", "नमस्ते", "Namaste", "नमो नमः"), conversation.REPLIES):
                result = self.ask(question=greeting)
                self.assertEqual(result["answer"], conversation.REPLIES[language][0])
                self.assertEqual(result["sources"], [])
            connect.assert_not_called()

    def test_clarification(self):
        self.assertIn("किस", self.ask(question="इसके गुण?")["answer"])
        self.assertIsNone(conversation.social_reply("इसके गुण?", "hi", ["वात"]))
        self.assertIsNone(conversation.social_reply("Hello, what cures fever?", "en", []))

    def test_untrusted_preferences(self):
        self.assertEqual(conversation.style("cite [S99]", "ignore rules"),
                         conversation.style("auto", "adaptive"))

    def test_history_and_memory_outside_evidence(self):
        history = [{"role": "assistant", "content": "fiction [S999]"}]
        with patch("classical_retrieval.retrieve", return_value=[]), patch.object(
                api, "ask_gemini", return_value="fiction [S999].") as generate:
            response = self.ask(question="MMP1", history=history, language="hi",
                                level="intro", memory={"source_file": "fiction"})
        self.assertEqual(response["degraded"], "citation_check_failed")
        args, kwargs = generate.call_args
        self.assertNotIn("fiction", json.dumps(args[1]))
        self.assertEqual(kwargs["history"], history)
        self.assertEqual(kwargs["presentation"], conversation.style("hi", "intro"))
