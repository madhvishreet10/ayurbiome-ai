"""Run with python tests/research_browser.py and Playwright + Chromium installed."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright, expect

PUBLIC = Path(__file__).resolve().parents[1] / "public"


def exercise(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 780})
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def route(r):
        if "/api/search?" in r.request.url:
            return r.fulfill(json={"plants": [{"plant_id": "P1", "scientific_name": "Centella asiatica"}]})
        if "/api/graph?" in r.request.url:
            return r.fulfill(json={"found": True, "plant": {"scientific_name": "Centella asiatica"},
                                   "nodes": [], "edges": [], "limitations": []})
        if r.request.url.endswith("/api/ask"):
            data = r.request.post_data_json
            requests.append(data)
            if data["question"] == "offline":
                return r.fulfill(status=503, json={"error": "Unavailable"})
            return r.fulfill(json={
                "answer": "**गुणाः** [S1]\n\n|Term|Meaning|\n|---|---|\n|वात|Vata|\n<img src=x onerror=alert(1)>",
                "sources": [{"source_id": "S1", "source_name": "Corpus",
                             "original_passage": "मूलम्", "citation_or_url": "javascript:alert(1)"}],
            })
        path = PUBLIC / r.request.url.split("/")[-1]
        if path.is_file():
            return r.fulfill(path=path)
        r.abort()

    page.route("**/*", route)
    page.goto("https://local.test/research.html")
    find = page.locator
    page.set_default_timeout(15000)
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.click("#preferences")
    page.select_option("#language", "sa")
    page.select_option("#level", "intro")
    page.select_option("#goal", "exam")
    page.select_option("#format", "steps")
    page.click("#settings button.close")

    def ask(question):
        page.fill("#question", question)
        page.click("#ask")
        expect(find("#ask")).to_be_enabled()

    page.click("#tools")
    page.fill("#query", "Centella")
    page.click("#search")
    page.click("[data-plant]")
    expect(find("#graphStatus")).to_have_text("Centella asiatica")
    page.click("#workspace .close")
    ask("Vata")
    assert requests[-1]["plant"] == "P1"
    expect(find("article table")).to_be_visible()
    assert not find("article img,article a").count()
    page.click(".cite")
    expect(find(".passage")).to_have_text("मूलम्")
    assert page.evaluate("localStorage.length") == 0
    page.get_by_text("Save question on this browser").click()
    page.click("#preferences")
    expect(find("#studyList")).to_contain_text("Vata")
    page.check("#remember")
    page.check("#saveChats")
    page.click("#settings button.close")
    page.reload()
    expect(find("#focusPlant")).to_contain_text("Centella asiatica")
    page.get_by_text("Go deeper",exact=True).click()
    expect(find("#question")).to_have_value("Go deeper")
    ask("तस्य गुणाः")
    assert requests[-1]["plant"] == "P1"
    assert requests[-1]["goal"] == "exam" and requests[-1]["format"] == "steps"
    assert requests[-1]["history"][0]["content"] == "Vata"
    assert requests[-1]["level"] == "intro" and requests[-1]["language"] == "sa"
    page.click("#newChat")
    ask("offline")
    expect(find("#failure")).to_be_visible()
    assert requests[-1]["history"] == [] and not requests[-1]["plant"]
    if width < 760:
        page.click("#drawer summary")
    page.click("#threads button")
    expect(find("article")).to_have_count(2)
    page.click("#preferences")
    page.click("#studyList .secondary")
    expect(find("#question")).to_have_value("Vata")
    assert len(requests) == 3
    page.click("#preferences")
    page.get_by_text("Forget", exact=True).click()
    expect(find("#studyList")).to_contain_text("No saved questions")
    page.click("#erase")
    page.reload()
    assert page.evaluate("localStorage.length") == 0
    expect(find("#welcome")).to_be_visible()
    assert not errors, errors
    page.close()
    print(f"Browser flows passed at {width}px")


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
    for size in (360, 1366):
        exercise(browser, size)
    browser.close()
