# AyurBiom Advisor — Full-Corpus IMPPAT 3.0 Ayurvedic Skincare Intelligence

Complete runnable source code for the **AyurBiom Advisor** web application built from the 7 IMPPAT 3.0 TSV datasets (4,155 plants, 18,304 canonical phytochemicals, 1,031 skin-linked compounds, 972 skin-target bioactivity measurements, and 541 ISBN-cited API monographs).

## Project Structure

```text
ayurbiom_project/
├── index.html                        # Ready-to-run standalone app (all 4,155 plants embedded)
├── frontend/
│   └── advisor_template.html         # Clean, editable HTML/CSS/JS frontend source
├── backend/
│   ├── schema.sql                    # 16-table normalized relational schema + 7-tier evidence rules
│   ├── build_imppat_db.py            # Stage 2 ETL + Quality Control pipeline (7 TSVs -> SQLite)
│   ├── photoaging_prototype.py       # CLI audit script for MMP1, MMP2, MMP9, ELANE, NFE2L2
│   └── server.py                     # Zero-dependency Python 3 HTTP + SQLite API server
└── README.md
```

## Quickstart

### Option A — Instant Browser Launch (Zero Setup)
Open `index.html` directly in any desktop or mobile browser. It runs with all **4,155 plants**, **1,031 skin-linked phytochemicals**, **972 quantitative bioactivity records**, and **541 API monographs** pre-indexed.

### Option B — Full Local Server + SQLite API
1. Place the 7 IMPPAT 3.0 `.tsv` files in a local folder and update `DATA_DIR` in `backend/build_imppat_db.py`.
2. Build the normalized SQLite database:
   ```bash
   python3 backend/build_imppat_db.py
   ```
3. Start the server (Python 3 standard library only—no `pip install` required):
   ```bash
   python3 backend/server.py
   ```
   Visit `http://localhost:8000` (API routes: `/api/stats`, `/api/plants?q=Curcuma`, `/api/phytochemicals?q=Ursolic`, `/api/photoaging?gene=MMP1`).

### Option C — Static Web Deployment (Vercel / Netlify / Cloudflare Pages)
Deploy the root folder containing `index.html` directly as a static site.
