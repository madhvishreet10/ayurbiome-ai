# AyurBiome Private Research Library — Architecture & Execution Plan

## Product objective
Build a private, multilingual, source-traceable Ayurveda and biomedical research library. It will support discovery, metadata harvesting, licensed document acquisition, extraction/OCR, structured indexing, evidence review, and retrieval-augmented research answers. It is not a model-training corpus by default.

## Scope
1. Classical Ayurveda: Samhitas, commentaries, Nighantus, classical compendia.
2. Academic Ayurveda: BAMS subject references, MD/MS and PhD theses, dissertations.
3. Official literature: pharmacopoeias, formularies, monographs, CCRAS and Ministry of AYUSH publications.
4. Modern science: journal articles, systematic reviews, clinical trials, botanical, phytochemical, pharmacological and toxicological research.
5. Languages: Sanskrit, Hindi and English initially; extendable to other Indian languages.

## Architecture
- Source connectors: repository-specific adapters. Start with Shodhganga metadata via OAI-PMH where available; NCBI E-utilities for PubMed/PMC discovery; manual/curated imports for classical texts and official publications.
- Metadata registry: repository, external record ID, title, author, institution, degree, year, abstract, language, identifiers, licence and source provenance.
- Acquisition gate: metadata may be harvested independently; file download is allowed only when the source's licence/terms permit it. Restricted or uncertain records remain metadata-only or require permission.
- Private object storage: original PDFs and OCR derivatives stored outside GitHub and outside the ephemeral Render filesystem. Use private buckets, encryption at rest, signed short-lived download URLs and backups.
- Relational metadata store: PostgreSQL for production document, asset, job, subject and evidence records. Keep the existing IMPPAT SQLite database as a separate generated scientific dataset during the first iteration.
- Processing workers: queued jobs for download, malware/file validation, PDF text extraction, OCR, language detection, structure parsing, chunking, checksums and retry.
- Search: full-text index first; add multilingual semantic/vector retrieval after baseline quality tests. Keep exact page/section locators.
- Research layer: entity linking and evidence assertions with distinct evidence categories. Model suggestions remain unverified until reviewed; never auto-promote model output to scientific fact.
- Private application: authentication and authorization before exposing document metadata, extracted passages or original files. The existing research API is not yet a private authenticated library service; implement access controls before library endpoints.
- Observability: import dashboard with counts, job status, rights status, extraction confidence, failures and audit events.

## Data model
See `source/backend/library_schema.sql`. It defines repositories, document metadata, source records, private asset object keys, sections, passages, subjects, entity mentions, evidence assertions and ingestion jobs. It does not store PDF binaries in SQLite.

## Phased delivery
### Phase 0 — Foundation and safeguards
- Commit library schema and architecture.
- Confirm repository connectors and rights policy.
- Add authentication, authorization and audit logging.
- Select private object storage and production PostgreSQL.
- Do not upload PDFs to GitHub or expose them through the current unauthenticated API.

### Phase 1 — Metadata-only discovery
- Shodhganga OAI-PMH metadata connector (subject filters for Ayurveda).
- NCBI E-utilities connector for PubMed/PMC metadata.
- Manual source registry for Samhita editions, commentaries, official texts and institutional resources.
- Deduplicate by repository ID, DOI/PMID, handle and normalized metadata.
- Produce a review queue; no automatic full-text bulk download.

### Phase 2 — Controlled document acquisition
- Download only openly licensed/permitted full text.
- Store source URL, licence, rights decision, checksum and retrieval date.
- Restricted/unclear items remain metadata-only until permission is established.
- Add user upload for files the user has rights to store and process.

### Phase 3 — Extraction and indexing
- Native PDF text extraction, then OCR fallback for scanned pages.
- Preserve page boundaries, section headings, tables, script and language.
- Sanskrit OCR receives separate quality evaluation and human review.
- Index exact text and page references before adding embeddings.

### Phase 4 — Research intelligence
- Curated taxonomy and subject mapping.
- Cross-text and cross-study comparison.
- Evidence grading by study design and source quality.
- Contradiction and research-gap detection.
- Retrieval-grounded answers with page-level citations and uncertainty notes.

## Initial source adapters
- Shodhganga/INFLIBNET: DSpace-based repository; OAI-PMH and Dublin Core metadata support are documented by INFLIBNET. Check current endpoint availability, terms and rate limits before implementation.
- PubMed/PMC: use NCBI E-utilities and PMC APIs, not HTML scraping. Respect NCBI request-rate and reuse policies.
- Internet Archive: metadata discovery API can support catalogue discovery; each item’s rights and access conditions must be checked separately.

## Acceptance tests
- Every ingested record has a source and rights status.
- No full text is downloaded where rights are unknown or disallow it.
- Every extracted passage resolves to a document and page/section locator.
- Duplicate files are detected by SHA-256.
- OCR confidence is stored; low-confidence Sanskrit passages are flagged.
- Search results show source title, edition/year, page and access status.
- Private documents cannot be accessed without authenticated authorization.
- AI answers cite retrieved passages and distinguish classical statements, commentarial interpretation, experimental studies and clinical evidence.
- No generated assertion is treated as curated fact without review.

## Current limitations / decisions still required
- No private object-storage bucket or production PostgreSQL has been provisioned yet.
- No authentication layer protects the current research API.
- No bulk source connector has been deployed yet.
- Existing Render service is on a free plan; do not use its ephemeral filesystem as the permanent document store.
- The current IMPPAT corpus remains separate and must not be overwritten by library ingestion.
