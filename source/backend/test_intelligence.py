"""No external requests. Provider calls are intercepted before they leave the process."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import conversation
import openai_provider
import research_api as api
from generation_context import evidence
from usage_budget import reserve, BudgetBlocked


def response(text="Text [S1]."):
    return io.BytesIO(json.dumps(dict(status="completed", usage=dict(input_tokens=51, output_tokens=7),
        output=[dict(type="message", content=[dict(type="output_text", text=text)])])).encode())


def context():
    return {"source_catalog":[dict(source_id="S1", source_name="Book", source_identifier="p1",
                                   original_passage="Text", evidence_type="TEXTBOOK_BACKGROUND")]}


class GenerationTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = str(Path(d.name)/"ledger.sqlite")
        self.enterContext(patch.dict(os.environ, dict(OPENAI_API_KEY="offline-fixture",
            AI_USAGE_SQLITE=self.path, AI_DAILY_CALL_LIMIT="3", AI_TOTAL_CALL_LIMIT="4"), clear=True))
        self.http = self.enterContext(patch("urllib.request.urlopen"))
        self.enterContext(patch.object(api, "GEMINI_API_KEY", "offline-fixture"))

    def test_primary_and_isolation(self):
        self.http.return_value = response()
        result = api.ask_gemini("Explain", context(), presentation="step by step",
                                history=[{"role":"user","content":"old [S100]"}])
        self.assertEqual(result, "Text [S1].")
        req = self.http.call_args.args[0]
        self.assertEqual(req.full_url,"https://api.openai.com/v1/responses")
        packet = json.loads(req.data)
        self.assertFalse(packet["store"])
        self.assertIn("step by step",packet["instructions"])
        self.assertNotIn("old",json.dumps(json.loads(packet["input"])["retrieved_sources"]))
        with sqlite3.connect(self.path) as conn:
            self.assertEqual(conn.execute("SELECT input_tokens,output_tokens FROM ayurbiome_ai_usage").fetchone(),(51,7))

    def test_disabled_or_missing_ledger(self):
        for key in ("AI_USAGE_SQLITE","AI_TOTAL_CALL_LIMIT","AI_DAILY_CALL_LIMIT"):
            with patch.dict(os.environ,{key:""}), self.assertRaises(BudgetBlocked):
                api.ask_gemini("Explain",context())
        self.http.assert_not_called()

    def test_no_silent_fallback(self):
        self.http.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            api.ask_gemini("Q", context())
        self.assertEqual(self.http.call_count, 1)

    def test_fallback_and_shared_quota(self):
        os.environ.update(AI_GEMINI_FALLBACK="1", AI_DAILY_CALL_LIMIT="2")
        self.http.side_effect = [TimeoutError(), io.BytesIO(json.dumps(
            {"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"A [S1]."}]}}]}).encode())]
        self.assertEqual(api.ask_gemini("Q", context()), "A [S1].")
        self.assertIn("generativelanguage.googleapis.com", self.http.call_args.args[0].full_url)
        with self.assertRaises(BudgetBlocked):
            api.ask_gemini("Q",context())
        self.assertEqual(self.http.call_count, 2)

    def test_failed_attempt_charged(self):
        os.environ.update(AI_GEMINI_FALLBACK="1", AI_TOTAL_CALL_LIMIT="1")
        self.http.side_effect = TimeoutError()
        with self.assertRaises(BudgetBlocked):
            api.ask_gemini("Q",context())
        self.assertEqual(self.http.call_count, 1)

    def test_parallel_and_daily_rollover(self):
        def attempt(_):
            try:
                reserve("openai",100)
                return 1
            except BudgetBlocked:
                return 0
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sum(pool.map(attempt, range(16))),3)
        with sqlite3.connect(self.path) as conn:
            conn.execute("UPDATE ayurbiome_ai_usage SET day_utc='2001-01-01'")
        self.assertEqual(attempt(0),1)
        self.assertEqual(attempt(0),0)

    def test_oversize(self):
        with self.assertRaises(BudgetBlocked):
            openai_provider.generate("क"*22000)
        self.http.assert_not_called()

    def test_incomplete(self):
        self.http.return_value = io.BytesIO(b'{"status":"incomplete"}')
        with self.assertRaises(RuntimeError):
            api.ask_gemini("Q",context())

    def test_cannot_cite_omitted_passage(self):
        ctx = context()
        ctx["source_catalog"].append(dict(source_id="S9", source_name="Omitted",
            source_identifier="", citation_or_url=""))
        self.http.return_value = response("Text [S9].")
        self.assertEqual(api.ask_gemini("Q",ctx), "")

    def test_budget_survives_new_process(self):
        import subprocess
        import sys
        reserve("openai",100)
        os.environ["AI_TOTAL_CALL_LIMIT"]="1"
        script = "from usage_budget import *\ntry: reserve('openai',100)\nexcept BudgetBlocked: exit(0)\nexit(1)"
        subprocess.run([sys.executable, "-c", script], check=True)

    def test_fallback_disabled_on_bad_citation(self):
        os.environ["AI_GEMINI_FALLBACK"]="1"
        self.http.return_value = response("No evidence [S999].")
        self.assertEqual(api.ask_gemini("Q", context()), "")
        self.assertEqual(self.http.call_count,1)

    def test_large_graph(self):
        ctx = context()
        ctx["source_catalog"].append(dict(source_id="S2",source_name="IMPPAT",
                                           source_identifier="",citation_or_url=""))
        ctx["plant_graphs"] = [dict(nodes=[dict(id="plant",label="Centella")],
            edges=[{"source_file":"IMPPAT","from":"plant","to":"target"}]*5000)]
        self.assertEqual(len(evidence(ctx)[1]["records"]),10)
        self.http.return_value = response()
        api.ask_gemini("Q",ctx)
        self.assertLess(len(json.loads(self.http.call_args.args[0].data)["input"]),60000)


class ContextTests(unittest.TestCase):
    def test_teaching(self):
        self.assertIn("first principles",conversation.teaching("simplify it","exam","brief"))
        self.assertIn("exam",conversation.teaching("Explain","exam","steps"))
        self.assertEqual(conversation.teaching("Explain","ignore rules","[S1]"),"")

    def test_topic(self):
        for q in ["Go deeper","उदाहरण दीजिए","aur batao","विस्तरेण कथय"]:
            self.assertEqual(conversation.topic(q,["heart valves","Explain it more simply"]),"heart valves")
        self.assertEqual(conversation.topic("skin barrier",["heart valves"]),"skin barrier")
        self.assertIn("vata",conversation.topic("इसके गुण?",["वात"]).lower().replace("वात","vata"))
