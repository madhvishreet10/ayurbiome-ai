-- AyurBiome Private Research Library: metadata and provenance schema.
-- This schema stores metadata and extracted text references, NOT original PDF binaries.
-- Original files must live in private object storage with access-controlled object keys.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS library_repository (
  repository_id TEXT PRIMARY KEY,
  repository_name TEXT NOT NULL,
  repository_type TEXT NOT NULL,
  base_url TEXT NOT NULL,
  protocol TEXT NOT NULL DEFAULT 'MANUAL',
  terms_url TEXT,
  harvesting_enabled INTEGER NOT NULL DEFAULT 0 CHECK (harvesting_enabled IN (0,1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(repository_name, base_url)
);

CREATE TABLE IF NOT EXISTS library_document (
  document_id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  document_type TEXT NOT NULL CHECK (document_type IN (
    'CLASSICAL_TEXT','COMMENTARY','TEXTBOOK','THESIS','DISSERTATION',
    'JOURNAL_ARTICLE','REVIEW','CLINICAL_TRIAL','PHARMACOPOEIA',
    'FORMULARY','MONOGRAPH','GOVERNMENT_REPORT','DATASET','OTHER'
  )),
  language_codes TEXT,
  authors_json TEXT,
  contributors_json TEXT,
  institution TEXT,
  department TEXT,
  degree TEXT,
  publication_year INTEGER,
  publisher TEXT,
  edition TEXT,
  volume TEXT,
  isbn TEXT,
  doi TEXT,
  pmid TEXT,
  repository_handle TEXT,
  abstract_text TEXT,
  keywords_json TEXT,
  source_url TEXT,
  source_repository_id TEXT REFERENCES library_repository(repository_id),
  licence_name TEXT,
  licence_url TEXT,
  rights_status TEXT NOT NULL DEFAULT 'UNKNOWN' CHECK (rights_status IN (
    'PUBLIC_DOMAIN','OPEN_ACCESS_REUSE_ALLOWED','ACCESS_ALLOWED_REUSE_RESTRICTED',
    'METADATA_ONLY','PERMISSION_REQUIRED','UNKNOWN'
  )),
  rights_notes TEXT,
  access_scope TEXT NOT NULL DEFAULT 'PRIVATE' CHECK (access_scope IN ('PRIVATE','RESTRICTED')),
  processing_status TEXT NOT NULL DEFAULT 'DISCOVERED' CHECK (processing_status IN (
    'DISCOVERED','METADATA_REVIEW','QUEUED','DOWNLOADED','EXTRACTED',
    'OCR_REQUIRED','INDEXED','FAILED','REJECTED'
  )),
  canonical_sha256 TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_library_document_sha
  ON library_document(canonical_sha256) WHERE canonical_sha256 IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_library_document_type_year
  ON library_document(document_type, publication_year);
CREATE INDEX IF NOT EXISTS idx_library_document_status
  ON library_document(processing_status, rights_status);
CREATE INDEX IF NOT EXISTS idx_library_document_title
  ON library_document(title);

CREATE TABLE IF NOT EXISTS library_source_record (
  source_record_id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id TEXT NOT NULL REFERENCES library_document(document_id) ON DELETE CASCADE,
  repository_id TEXT REFERENCES library_repository(repository_id),
  external_record_id TEXT,
  metadata_format TEXT,
  raw_metadata TEXT,
  record_url TEXT,
  harvested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(repository_id, external_record_id)
);

CREATE TABLE IF NOT EXISTS library_asset (
  asset_id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES library_document(document_id) ON DELETE CASCADE,
  asset_role TEXT NOT NULL CHECK (asset_role IN ('ORIGINAL','OCR_PDF','EXTRACTED_TEXT','SUPPLEMENT','IMAGE','OTHER')),
  object_store_key TEXT NOT NULL,
  media_type TEXT,
  file_size_bytes INTEGER,
  sha256 TEXT,
  page_count INTEGER,
  is_encrypted INTEGER NOT NULL DEFAULT 0 CHECK (is_encrypted IN (0,1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(document_id, asset_role, sha256)
);

CREATE TABLE IF NOT EXISTS library_section (
  section_id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES library_document(document_id) ON DELETE CASCADE,
  parent_section_id TEXT REFERENCES library_section(section_id),
  section_type TEXT NOT NULL,
  heading TEXT,
  sequence_number INTEGER,
  page_start INTEGER,
  page_end INTEGER,
  source_locator TEXT,
  language_code TEXT,
  text_content TEXT,
  extraction_confidence REAL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_library_section_document
  ON library_section(document_id, sequence_number);

CREATE TABLE IF NOT EXISTS library_passage (
  passage_id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES library_document(document_id) ON DELETE CASCADE,
  section_id TEXT REFERENCES library_section(section_id) ON DELETE SET NULL,
  passage_number INTEGER NOT NULL,
  page_number INTEGER,
  text_content TEXT NOT NULL,
  language_code TEXT,
  extraction_method TEXT NOT NULL DEFAULT 'TEXT_LAYER',
  extraction_confidence REAL,
  content_sha256 TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(document_id, passage_number)
);
CREATE INDEX IF NOT EXISTS idx_library_passage_document_page
  ON library_passage(document_id, page_number);

CREATE TABLE IF NOT EXISTS library_subject (
  subject_id TEXT PRIMARY KEY,
  preferred_label TEXT NOT NULL,
  subject_scheme TEXT NOT NULL,
  language_code TEXT,
  external_identifier TEXT,
  UNIQUE(preferred_label, subject_scheme)
);

CREATE TABLE IF NOT EXISTS library_document_subject (
  document_id TEXT NOT NULL REFERENCES library_document(document_id) ON DELETE CASCADE,
  subject_id TEXT NOT NULL REFERENCES library_subject(subject_id) ON DELETE CASCADE,
  assignment_method TEXT NOT NULL CHECK (assignment_method IN ('CURATED','METADATA','MODEL_SUGGESTED')),
  confidence REAL,
  PRIMARY KEY(document_id, subject_id)
);

CREATE TABLE IF NOT EXISTS library_entity_mention (
  mention_id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES library_document(document_id) ON DELETE CASCADE,
  passage_id TEXT REFERENCES library_passage(passage_id) ON DELETE CASCADE,
  entity_type TEXT NOT NULL,
  surface_form TEXT NOT NULL,
  normalized_entity_id TEXT,
  language_code TEXT,
  extraction_method TEXT NOT NULL,
  confidence REAL,
  review_status TEXT NOT NULL DEFAULT 'UNREVIEWED' CHECK (review_status IN ('UNREVIEWED','ACCEPTED','REJECTED'))
);

CREATE TABLE IF NOT EXISTS library_evidence_assertion (
  assertion_id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES library_document(document_id) ON DELETE CASCADE,
  passage_id TEXT REFERENCES library_passage(passage_id) ON DELETE SET NULL,
  subject_entity_id TEXT,
  predicate TEXT NOT NULL,
  object_entity_id TEXT,
  assertion_text TEXT NOT NULL,
  evidence_type TEXT NOT NULL CHECK (evidence_type IN (
    'CLASSICAL_STATEMENT','COMMENTARY_INTERPRETATION','IN_VITRO',
    'ANIMAL','HUMAN_OBSERVATIONAL','HUMAN_INTERVENTIONAL',
    'SYSTEMATIC_REVIEW','META_ANALYSIS','DATABASE_ASSOCIATION','OTHER'
  )),
  study_design TEXT,
  population_or_model TEXT,
  outcome TEXT,
  curator_status TEXT NOT NULL DEFAULT 'MODEL_SUGGESTED' CHECK (curator_status IN ('MODEL_SUGGESTED','CURATOR_REVIEW','CURATED','REJECTED')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_library_assertion_evidence
  ON library_evidence_assertion(evidence_type, curator_status);

CREATE TABLE IF NOT EXISTS library_ingestion_job (
  job_id TEXT PRIMARY KEY,
  repository_id TEXT REFERENCES library_repository(repository_id),
  job_type TEXT NOT NULL CHECK (job_type IN ('HARVEST_METADATA','DOWNLOAD_ASSETS','EXTRACT_TEXT','OCR','INDEX','REPROCESS')),
  status TEXT NOT NULL DEFAULT 'QUEUED' CHECK (status IN ('QUEUED','RUNNING','SUCCEEDED','PARTIAL','FAILED','CANCELLED')),
  query_json TEXT,
  discovered_count INTEGER NOT NULL DEFAULT 0,
  processed_count INTEGER NOT NULL DEFAULT 0,
  skipped_count INTEGER NOT NULL DEFAULT 0,
  failed_count INTEGER NOT NULL DEFAULT 0,
  cursor_value TEXT,
  error_summary TEXT,
  started_at TEXT,
  finished_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_library_jobs_status
  ON library_ingestion_job(status, created_at);
