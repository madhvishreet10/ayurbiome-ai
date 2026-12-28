-- PostgreSQL upload registry for private AyurBiome PDF storage.
-- Apply once to LIBRARY_DATABASE_URL before enabling the admin upload portal.
CREATE TABLE IF NOT EXISTS library_upload (
  upload_id UUID PRIMARY KEY,
  original_filename TEXT NOT NULL,
  title TEXT NOT NULL,
  document_type TEXT NOT NULL CHECK (document_type IN (
    'CLASSICAL_TEXT','COMMENTARY','TEXTBOOK','THESIS','DISSERTATION',
    'JOURNAL_ARTICLE','REVIEW','CLINICAL_TRIAL','PHARMACOPOEIA',
    'FORMULARY','MONOGRAPH','GOVERNMENT_REPORT','DATASET','OTHER'
  )),
  language_code TEXT NOT NULL DEFAULT 'und',
  content_type TEXT NOT NULL CHECK (content_type = 'application/pdf'),
  file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes > 0 AND file_size_bytes <= 104857600),
  sha256 CHAR(64) NOT NULL UNIQUE,
  object_key TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'AWAITING_UPLOAD'
    CHECK (status IN ('AWAITING_UPLOAD','STORED_PRIVATE','FAILED')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  stored_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_library_upload_status_created
  ON library_upload(status, created_at DESC);
