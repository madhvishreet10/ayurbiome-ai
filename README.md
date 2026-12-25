# AyurBiome AI — AyurBiom Advisor

AyurBiom Advisor is an Ayurvedic skincare intelligence web app built on the IMPPAT 3.0 corpus: 4,155 Indian medicinal plants, 1,031 skin-linked phytochemicals, 972 skin-target bioactivity measurements and 541 ISBN-cited API monographs. Visitors describe their skin concerns and receive evidence-tiered, safety-screened plant suggestions, browse the full plant library, and read the safety and evidence limits of the data.

Live at https://ayurbiome-ai.netlify.app

## Technology

- A single static page (`public/index.html`) with the full dataset embedded as JSON — no server or database at runtime.
- Tailwind CSS (CDN), Lucide icons and Google Fonts loaded from their CDNs.
- Hosted on Netlify as a static site (`netlify.toml`, publish directory `public`, no build command).

## Running locally

Open `public/index.html` in a browser, or serve the folder:

```bash
npx serve public
# or
netlify dev
```

## Repository layout

- `public/` — the deployed site (`index.html`, `favicon.svg`).
- `source/frontend/advisor_template.html` — editable template; the `__ADVISOR_DATA_JSON__` placeholder is replaced with the exported corpus to produce `index.html`.
- `source/backend/` — offline research tooling: SQLite schema, the IMPPAT TSV → SQLite ETL/QC pipeline, a photoaging target audit script and a local Python API server. These are not deployed and need the original IMPPAT 3.0 TSV files to run.
- `source/ORIGINAL_README.md` — the original project notes.

## Possible next steps

- Move the SQLite-backed API (`/api/stats`, `/api/plants`, `/api/phytochemicals`, `/api/photoaging`) onto Netlify Database and Functions so the corpus can be queried and updated without regenerating the page.
- Replace the Tailwind CDN script with a compiled stylesheet for faster first load.
