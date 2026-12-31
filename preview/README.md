# AyurBiome study room

[Download the offline ZIP](https://raw.githubusercontent.com/madhvishreet10/ayurbiome-ai/library-r2-integration/preview/AyurBiome-preview.zip), extract it and open AyurBiome.html in a JavaScript-enabled browser.
On Android, extract with Files first. Some file viewers disable JavaScript.

Try asking “Vata ke guna kya hain?”, then “Compare it with Pitta” and
“Please simplify those”. Tap a source to see the original passage, or
choose Quiz me. Reset clears the session.

This standalone demonstration uses local topic and follow-up rules. No
model calls, authentication, cookies, analytics, external scripts or database
are involved. The only outbound links are optional source and licence links.
Its scope is five passages from the public SARIT Aṣṭāṅgahṛdayasaṃhitā
edition, with study glosses and attribution in the source panels. It is not
a medical service or a complete edition.

Run `python evaluation/mobile_preview.py` with Playwright and Chromium
installed to exercise English, Hindi and Hinglish, citation text, quizzes,
follow-ups, refusal behavior and responsive touch layouts. The harness feeds
the standalone HTML into an isolated offline browser. This does not emulate
a particular Android file manager.
