# AyurBiome Research Intelligence — deployment

## What is in this repository

- `source/backend/build_imppat_db.py`: builds the local SQLite research database from the checked-in IMPPAT TSV source files.
- `source/backend/research_schema.sql`: additive tables for curated mechanisms and explicit research gaps. A mechanism link must have a source reference or a citation plus URL.
- `source/backend/research_api.py`: search, plant-to-phytochemical-to-target graph, evidence traceability, research-gap report, and retrieval-first AI question endpoint.
- `source/backend/smoke_test_research_api.py`: CI smoke test.
- `public/research.html`: browser research interface, linked from the Advisor navigation.
- `render.yaml`: Render Blueprint for the Python API service.

## Deploy the API on Render

1. Sign in to Render and choose **New → Blueprint**.
2. Connect the GitHub repository `madhvishreet10/ayurbiome-ai`.
3. Select the `render.yaml` Blueprint and create the service.
4. In the Render service's Environment settings, add `GEMINI_API_KEY` as a secret. Never commit the key to GitHub or put it in the browser.
5. Wait for the deploy to finish. Open `https://YOUR-API.onrender.com/health`; it should return JSON with `"ok": true`.
6. Open the Netlify site and choose **Research Intelligence** in the top navigation. Paste the API service base URL into the API URL field and select **Connect API**.

The Blueprint sets CORS to the current Netlify site origin. If the Netlify domain changes, update `CORS_ORIGIN` in Render.

## API routes

- `GET /health`
- `GET /api/search?q=...`
- `GET /api/graph?plant=...`
- `GET /api/evidence?plant_id=...`
- `GET /api/gaps`
- `POST /api/ask` with JSON `{"question":"...","plant":"optional plant_id"}`

## Scientific integrity limits

- IMPPAT association rows are reported as database associations, not proof of a biological effect.
- Raw bioactivity values retain their source evidence tier and parse status.
- The API does not generate mechanism edges from AI output. Mechanism links appear only after a curator inserts a source-backed record into `target_mechanism_evidence`.
- IMPPAT file identifiers are source provenance, not automatically primary-paper citations. Missing primary citations remain visible as research gaps.
- The current source corpus is not a complete digitized Samhita/classical-text corpus and does not provide human cosmetic clinical trial records. Add those only through separately licensed/verified sources with page-level or DOI/PMID provenance.
- AI output is a research aid, not diagnosis, treatment, or proof of efficacy.
