"""Real browser + WSGI. The provider fixture never contacts OpenAI."""

import hashlib, json, os, secrets, shutil, sys, tempfile, threading
from pathlib import Path
from unittest.mock import patch
from wsgiref.simple_server import make_server, WSGIRequestHandler
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
import alpha_server as app


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


seen = []
release = threading.Event()


def provider(prompt, *, instructions):
    data = json.loads(prompt)
    seen.append(data)
    if data["retrieved_sources"]:
        yield "Dry [S1]"
        return
    if "blind study" in data["question"]:
        yield "Invalid [S99]"
        return
    yield "**First paragraph**\n\n"
    release.wait(6)
    yield "- <img src=x onerror=alert(1)>"


def run(browser, url, width, code):
    context = browser.new_context(
        viewport={"width": width, "height": 750},
        is_mobile=width < 600,
        has_touch=width < 600,
    )
    page = context.new_page()
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    expect(page.locator("#session")).to_have_text("Sign in")

    def send(q):
        page.fill("#question", q)
        page.click("#send")
        expect(page.locator("#send")).to_have_attribute("aria-label", "Send message")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

    def new():
        if width < 850:
            page.click("#menu")
        page.click("#fresh")

    page.locator("[data-q]").first.click()
    expect(page.locator(".refs")).to_contain_text("2 sources")
    page.click(".refs")
    expect(page.locator(".evidence").first).to_contain_text("Classical text")
    expect(page.locator("#sources q").first).to_contain_text("rūkṣo")
    page.click("#panel .close")
    send("मूल श्लोक दिखाओ")
    expect(page.locator("article").last).to_contain_text("रूक्षो")
    expect(page.locator("article").last).to_contain_text("Ah.1.1.011c")
    send("कफ के गुण सरल भाषा में समझाओ")
    reply = page.locator("article").last
    expect(reply.locator("h3")).to_be_in_viewport()
    expect(reply.locator("li")).to_have_count(7)
    expect(reply).to_contain_text("काँच")
    expect(reply).to_contain_text("Ah.1.1.012a")
    send("Kapha nature")
    expect(page.locator("article").last).to_contain_text("constitution")
    send("कफ के गुण समझाओ")
    expect(page.locator("article").last).to_contain_text("भारी")
    send("Pitta ke guna kya hain?")
    expect(page.locator("article").last).to_contain_text("garam")
    send("Compare it with Vata")
    expect(page.locator("article").last).to_contain_text("lightness")
    send("MMP1")
    page.locator(".refs").last.click()
    expect(page.locator("#sources")).to_contain_text("P03956")
    page.click("#panel .close")
    expect(page.locator(".evidence").first).to_contain_text("Protein annotation")
    send("Hindi mein")
    expect(page.locator("article").last).to_contain_text("MMP1")
    page.locator(".refs").last.click()
    expect(page.locator("#sources")).to_contain_text("P03956")
    page.click("#panel .close")
    assert not page.evaluate("localStorage.length")
    page.reload()
    expect(page.locator("#thread article")).to_have_count(0)
    page.click("#memory")
    page.check("#consent")
    page.check("#rememberNote")
    page.fill("#note", "First year BAMS")
    page.click("#save")
    send("Vata")
    page.reload()
    if width < 850:
        page.click("#menu")
    page.click("#history button")
    expect(page.locator("#thread")).to_contain_text("mobile")
    page.click("#session")
    page.fill("#invite", code)
    page.click("#login button")
    expect(page.locator("#session")).to_have_text("GPT enabled")
    assert not page.evaluate("document.cookie")
    page.click("#session")
    page.click("#checkLedger")
    expect(page.locator("#ledgerResult")).to_contain_text("Ledger unavailable")
    page.click("#account .close")
    send("Explain it simply")
    expect(page.locator("article").last).to_contain_text("Dry")
    assert seen[-1]["unverified_history"][0]["content"] == "Vata"
    assert seen[-1]["preferences"] == "First year BAMS"
    assert seen[-1]["retrieved_sources"][0]["study_note"].startswith("Vata")
    release.clear()
    page.fill("#question", "How do researchers avoid bias?")
    page.click("#send")
    expect(page.locator("article").last.locator("strong")).to_be_visible()
    expect(page.locator("#send")).to_have_attribute("aria-label", "Stop response")
    release.set()
    expect(page.locator("article").last.locator("li")).to_be_visible()
    assert not page.locator("img").count()
    new()
    page.click("#memory")
    page.uncheck("#consent")
    page.click("#save")
    send("Kapha")
    assert seen[-1]["preferences"] == "First year BAMS"
    saved = page.evaluate("JSON.parse(localStorage.getItem('ayurbiome.study.v1'))")
    assert saved["chats"] == [] and saved["consent"] is False
    page.reload()
    expect(page.locator("#thread article")).to_have_count(0)
    page.click("#memory")
    expect(page.locator("#note")).to_have_value("First year BAMS")
    page.uncheck("#rememberNote")
    page.click("#save")
    send("How would you design a blind study?")
    assert seen[-1]["unverified_history"] == [] and not seen[-1]["preferences"]
    expect(page.locator("#thread")).to_contain_text("GPT unavailable")
    assert not page.evaluate("localStorage.length")
    page.click("#session")
    page.click("#account .close")
    page.click("#memory")
    page.check("#consent")
    page.click("#save")
    twin = page.context.new_page()
    twin.goto(url)
    expect(twin.locator("#memory")).to_have_text("Memory on")
    twin.click("#memory")
    twin.once("dialog", lambda dialog: dialog.accept())
    twin.click("#clear")
    expect(page.locator("#memory")).to_have_text("Memory off")
    expect(page.locator("#thread article")).to_have_count(0)
    twin.close()
    send("Vata")
    assert not page.evaluate("localStorage.length")
    page.click("#session")
    page.click("#logout")
    expect(page.locator("#session")).to_have_text("Sign in")
    assert not errors, errors
    context.close()
    print(width, "passed · isolated provider fixture", flush=True)


with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    code = secrets.token_urlsafe(32)
    config = dict(
        ALPHA_INVITE_SHA256=hashlib.sha256(code.encode()).hexdigest(),
        ALPHA_CHAT_FUNDED="yes",
        ALPHA_GPT="enabled",
        AI_USAGE_SQLITE=tmp + "/ledger",
        AI_DAILY_CALL_LIMIT="1",
        AI_TOTAL_CALL_LIMIT="1",
        OPENAI_API_KEY="fixture",
    )
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    with (
        patch.dict(os.environ, config, clear=True),
        patch("conversational_alpha.stream", provider),
        make_server("127.0.0.1", 0, app.application, handler_class=Quiet) as server,
    ):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for width in (320, 390, 430, 1280):
                app.WINDOW.clear()  # Independent browser scenarios
                run(browser, f"http://127.0.0.1:{server.server_port}/", width, code)
        finally:
            release.set()
            server.shutdown()
    browser.close()
