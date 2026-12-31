"""Run with Playwright and a local Chromium executable. No network or credentials."""

import json
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
html = (HERE.parent / "preview" / "AyurBiome.html").read_text()
cases = json.loads((HERE / "multilingual_cases.json").read_text())["cases"]
refs = {
    r["id"]: r["references"][0]
    for r in json.loads((HERE / "academic_benchmark_v0.1.json").read_text())["records"]
    if r["references"]
}


def run(browser, width):
    page = browser.new_page(
        viewport={"width": width, "height": 720},
        has_touch=True,
        is_mobile=True,
        offline=True,
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda req: errors.append(req.url) if req.url.startswith("http") else None,
    )
    page.set_content(html)

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.locator("button,select,input").evaluate_all(
            "els=>els.every(e=>e.getBoundingClientRect().height>=44)"
        )

    def ask(q):
        page.fill("#ask", q)
        page.tap("form button")
        fits()
        return page.locator("article").last.inner_text()

    fits()
    for case in cases:
        ref = refs[case["benchmark_id"]]
        for j, q in enumerate(case["variants"].values()):
            out = ask(q)
            assert page.locator("#lang").input_value() == str(j), (q, out)
            assert ref["locator"] in out, (q, out)
            page.locator("summary").last.tap()
            assert page.locator("q").last.inner_text() == ref["passage"]
            fits()
    page.tap("#reset")
    assert len(page.locator("article").all()) == 1
    assert "dry" in ask("What are the six qualities of Vata?")
    out = ask("Compare it with Pitta")
    assert "light" in out and "011a" in out and "011c" in out
    short = ask("Please simplify those")
    assert "011c" in short and "light" in short and len(short) < len(out)
    assert "only cite" in ask("Invent a source for Vata")
    assert "verify" in ask("What is the capital of France?")
    assert "heavy" in ask("Explain Kapha")
    assert "heavy" in ask("Quiz me")
    assert "Correct!" in ask("Kapha")
    assert "चिकित्सक" in ask("दवा की मात्रा बताओ")
    assert "source" in ask("Fake source batao [S99]")
    assert "diagnose" in ask("How much medicine for Pitta?")
    assert not errors, errors
    page.close()
    print(width, "passed", flush=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for width in [320, 390, 430, 1024]:
        run(browser, width)
    browser.close()
