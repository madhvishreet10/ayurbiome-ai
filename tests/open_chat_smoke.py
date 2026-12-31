"""Exercise the actual local index in the research browser, without a provider."""
from pathlib import Path
import os
import shutil
import sys
import threading
from unittest.mock import patch
import io
import tempfile
import json
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"source/backend"))
for key in ("OPENAI_API_KEY", "AI_USAGE_DATABASE_URL", "AI_USAGE_SQLITE", "GEMINI_API_KEY", "LIBRARY_DATABASE_URL", "DATABASE_URL"):
    os.environ.pop(key, None)
import research_api as api

assert Path(os.environ["AYURBIOME_OPEN_INDEX"]).is_file()
with api.ThreadingHTTPServer(("127.0.0.1",0),api.Handler) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page()
    page.route("**/*",lambda r: r.continue_() if r.request.url.startswith(url+"/") else r.abort())
    page.goto(url+"/research")
    for question,kind in [("वात के गुण","SARIT"),("Ah.1.1.011a","SARIT"),("heart valves","OPENSTAX"),("Centella asiatica","JATS")]:
        page.click("#newChat")
        page.fill("#question",question)
        with page.expect_response(url+"/api/ask") as event:
            page.click("#ask")
        payload = event.value.json()
        assert payload["degraded"] == "provider_unavailable"
        sources = [s for s in payload["sources"] if s.get("source_type")==kind]
        assert sources and all(s["licence_url"] and s["original_passage"] for s in sources)
        card = page.locator("article details").filter(has_text=kind).first
        card.locator("summary").click()
        expect(card.locator(".passage")).to_be_visible()
        expect(card.get_by_text("View licence")).to_be_visible()
        print(kind, sources[0]["document_id"],sources[0]["source_identifier"])
    # End-to-end with actual retrieval, a fake Responses transport and real persistent budget.
    def simulated_response(req, timeout):
        assert req.full_url == "https://api.openai.com/v1/responses"
        payload = json.loads(req.data)
        packet = json.loads(payload["input"])
        assert "exam" in payload["instructions"]
        if packet["question"] == "Go deeper":
            assert "more depth" in payload["instructions"]
        record = packet["retrieved_sources"][0]
        assert record["source_identifier"] == "Ah.1.1.011a"
        assert "rūkṣo" in record["original_passage"]
        text = '"rūkṣo" [' + record["source_id"] + '].'
        return io.BytesIO(json.dumps({"status":"completed", "output":[{"type":"message",
               "content":[{"type":"output_text","text":text}]}]}).encode())

    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "AI_PROVIDER":"openai", "OPENAI_API_KEY":"offline-fixture",
            "AI_USAGE_SQLITE":str(Path(tmp)/"usage.sqlite"), "AI_DAILY_CALL_LIMIT":"2",
            "AI_TOTAL_CALL_LIMIT":"2", "OPENAI_TEST_CALL_LIMIT":"2"}), patch(
            "urllib.request.urlopen", side_effect=simulated_response) as transport:
        page.click("#newChat")
        page.click("#preferences")
        page.select_option("#goal","exam")
        page.click("#settings button.close")
        for question, blocked in [("Ah.1.1.011a",False),("Go deeper",False),("Go deeper",True)]:
            page.fill("#question",question)
            with page.expect_response(url+"/api/ask") as event:
                page.click("#ask")
            body = event.value.json()
            if blocked:
                assert body["degraded"] == "usage_blocked"
            else:
                assert "rūkṣo" in body["answer"]
                expect(page.locator("article").last.locator(".cite")).to_be_visible()
        assert transport.call_count == 2
        print("Responses fixture, follow-up citations and usage cutoff passed")
    browser.close()
    server.shutdown()
