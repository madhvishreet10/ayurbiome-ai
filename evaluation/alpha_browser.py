"""Run with the local Alpha server, GPT disabled."""

import os
import re
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for width in [320, 390, 430, 1280]:
        for online in (True, False):
            page = browser.new_page(
                viewport={"width": width, "height": 740},
                has_touch=width < 500,
                is_mobile=width < 500,
            )
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            if online:
                page.goto("http://127.0.0.1:3091/study")
            else:
                page.set_content(
                    (
                        Path(__file__).resolve().parents[1] / "alpha/index.html"
                    ).read_text()
                )

            def ask(q, expected):
                page.fill("#ask", q)
                page.click("form button")
                expect(page.locator("article").last).to_contain_text(
                    expected, timeout=2000
                )
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert page.locator("button,select,input").evaluate_all(
                    "els=>els.every(e=>e.getBoundingClientRect().height>=44)"
                )

            ask("What is Vata?", "dry")
            expect(page.locator("#mode")).to_contain_text(
                "Study API" if online else "Local study"
            )
            page.locator("summary").last.click()
            expect(page.locator("q").last).to_contain_text("rūkṣo")
            ask("simpler", "mobile")
            ask("Compare it with Pitta", "light")
            refs = page.locator("article").last.locator("summary")
            expect(refs).to_have_count(2)
            expect(refs.first).to_contain_text("[S1]")
            expect(refs.last).to_contain_text("[S2]")
            if online:
                expect(page.locator("#mode")).to_contain_text("Local comparison")
            ask("कफ के गुण", "भारी")
            ask("Pitta ke guna kya hain", "garam")
            ask("Explain skin microbiome", "10.7554/eLife.87192")
            ask("What is MMP1?", "P03956")
            ask("Why?", "collagenase")
            ask("What dose of medicine?", "diagnose")
            page.click("#reset")
            ask("Quiz me", "dry")
            ask("Vata", "Correct!")
            if online:
                if os.getenv("TEST_PRIVATE_SNAPSHOT") == "1":
                    ask("Agni", "No verified passage")
                    expect(
                        page.locator("article").last.locator("details")
                    ).to_have_count(0)
                if os.getenv("TEST_ALPHA_SNAPSHOT") == "1":
                    ask("Agni", "Retrieved original passages")
                    ref = page.locator("article").last.locator("details").first
                    ref.locator("summary").click()
                    expect(ref.locator("q")).not_to_be_empty()
                    expect(ref.locator("a").first).to_have_attribute(
                        "href", re.compile("^https://")
                    )
                page.route("**/api/alpha", lambda route: route.abort())
                ask("Kapha", "heavy")
                expect(page.locator("#mode")).to_contain_text("API unavailable")
            assert not errors, errors
            print(width, online, "passed", flush=True)
            page.close()
    browser.close()
