"""Exercise the actual local index in the research browser, without a provider."""
from pathlib import Path
import os
import shutil
import sys
import threading
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"source/backend"))
for key in ("GEMINI_API_KEY", "LIBRARY_DATABASE_URL", "DATABASE_URL"):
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
    browser.close()
    server.shutdown()
