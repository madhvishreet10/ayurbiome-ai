# AGENTS.md

## Architecture
- Static site only. `public/index.html` is the entire app: HTML, a `<style>` block, an inline ~840 KB JSON blob in `<script id="advisor-data" type="application/json">` (line ~81), and vanilla JS that renders three views (Skincare Advisor, All 4,155 Plants, Safety & Limits) into `#mainContainer`.
- No build step. `netlify.toml` publishes `public/` with an empty build command. Do not add a framework unless the product needs it.
- Runtime dependencies come from CDNs: Tailwind (`cdn.tailwindcss.com`), Lucide icons (unpkg), Google Fonts.

## Key directories
- `public/` — deployed files.
- `source/frontend/advisor_template.html` — same page with `__ADVISOR_DATA_JSON__` in place of the data. Keep it in sync with `public/index.html` when editing UI code (head meta/favicon tags were added only to `public/index.html`).
- `source/backend/` — Python/SQLite research tooling (schema, ETL, QC, local API server). Not deployed; Netlify does not run it. If server features are needed, port them to Netlify Functions + Netlify Database rather than running Python.

## Conventions and non-obvious decisions
- The data line is huge; edit with targeted string replacements, never by rewriting or re-reading the whole file.
- Evidence tiers are deliberately conservative: database bioactivity ≠ cosmetic efficacy, and IMPPAT 3.0 has zero human cosmetic clinical studies. Keep the educational/not-medical-advice framing and the toxic/prohibited plant exclusion logic intact.
- Brand palette lives in `:root` CSS variables (forest green #1B3B2B, gold #B58D3D, ivory #FAF8F4).
