# Blocks 3–5 local acquisition

This run used a private SQLite FTS5 index. The workspace folder is `/workspace/ayurbiome-open`. The repository includes [the per-document inventory](inventory.json) and [the acquisition log](report.json). The full texts, models and database stay outside the public website and Git history.

| Imported material | Documents | Indexed passages |
| --- | ---: | ---: |
| SARIT Sanskrit TEI | 14 | 141,340 |
| OpenStax CNXML | 6 | 18,784 |
| Europe PMC discoveries via NCBI PMC Open Data and PLOS | 96 | 3,906 |
| Total | 116 | 164,030 |

SARIT editions include Caraka, Suśruta, Aṣṭāṅgahṛdaya, Aṣṭāṅgasaṅgraha, Bhela, Āyurvedasūtram chapters 1–5, Cakradatta, Siddhayoga, four Rasa works and two commentary editions. The individual headers grant CC BY-SA 3.0 or 4.0. The importer retains original script, editorial material and attribution. Generated positions are extraction identifiers only. Do not present them as verse numbers.

The six 2024 OpenStax editions cover Anatomy and Physiology 2e, Microbiology, Psychology 2e, Pharmacology for Nurses, Nutrition for Nurses and Population Health for Nurses. The pinned collections specify CC BY 4.0. Their 943 module references are checked against SHA-256 pins. The textbook digest is SHA-256 of the ordered hexadecimal collection and module digests. Nursing books are supplementary material. This set does not cover a complete MBBS syllabus.

Europe PMC supplied two discovery batches with 115 results. Its direct fullTextXML service returned errors during testing. The importer acquired 83 accepted JATS articles via NCBI PMC Open Data and 13 via the PLOS publisher. The local acquisition cache also contains excluded XML. Nine candidates failed discovery checks, seven failed publication-type checks and three lacked suitable unambiguous licensing. Only accepted bodies enter retrieval. Article identities are checked against DOI and, for PMC XML, PMCID. Source checks screen visible retraction indicators. They do not provide ongoing retraction monitoring or verify scientific claims.

The index contains selected text blocks from complete source files. It excludes media and standalone tables, skips marked reference and exercise sections, and preserves the source locator where available. Some paragraphs may include editorial annotations, embedded references or formatting artifacts. Chat excerpts are limited to 1,400 characters. Article excerpts remain unreviewed. No clinical outcomes or mechanism records are written.

## Rebuild

Use Python 3.11+ with SQLite FTS5, the backend requirements and a writable private directory outside the public tree. From the repository root run the following commands.

```sh
python source/backend/acquire_library.py /path/to/private-library
python source/backend/acquire_library.py /path/to/private-library --offline
python tests/verify_open_index.py /path/to/private-library
```

The first command downloads and checks edition files, Europe PMC search results and article XML. The second uses the same cache. Repeated imports skip duplicate identifiers, content, raw hashes and DOIs. Use a new directory for a new source snapshot. Inspect excluded events in the JSON output. Search results can change with time. The exact PMCID smoke check uses the captured run.

To enable chat locally, set `AYURBIOME_OPEN_INDEX` to the absolute path of `open.sqlite` on the research API host. Existing IMPPAT SQLite setup remains required. The optional open index is read-only at request time. With no model key, the source cards remain usable. Run `python tests/open_chat_smoke.py` with the index and IMPPAT paths set, Playwright and Chromium installed. It uses loopback and disables model access.

## OCR

Use Poppler, Tesseract 5 and the eng, hin and san models from [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast). The workspace models are in `/workspace/corpus/models`. The smoke test needs Pillow and DejaVu Sans and Noto Sans Devanagari fonts.

```sh
python tests/ocr_smoke.py /path/to/models
python source/backend/multilingual_ocr.py /path/to/authorized.pdf --language sa --models /path/to/models
```

The private PDF worker accepts `--ocr-models` after the existing upload and rights checks. Low-text pages retain OCR_REVIEW status, page number, extraction confidence and text for private review. The document remains OCR_REQUIRED. No OCR text was promoted to the public source catalog. Confidence is the mean Tesseract word score, not measured accuracy. The synthetic Sanskrit scan produced an extra trailing U+200C. Historical scans still need human assessment.
