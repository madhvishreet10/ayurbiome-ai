-- AyurBiome private library: metadata registration for the three PDFs uploaded on 2026-12-28.
-- This migration DOES NOT copy PDF binaries to GitHub or claim they are in private object storage.
-- Apply only after library_schema.sql has been applied to the private library database.
-- All records remain PRIVATE. Rights must be reviewed before indexing/reuse.

BEGIN;

INSERT OR IGNORE INTO library_repository
(repository_id, repository_name, repository_type, base_url, protocol, harvesting_enabled)
VALUES
('USER_UPLOADS', 'User-provided research library uploads', 'USER_UPLOAD', 'local://user-uploads', 'MANUAL', 0);

CREATE TABLE IF NOT EXISTS library_upload_manifest (
  upload_id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES library_document(document_id) ON DELETE CASCADE,
  original_filename TEXT NOT NULL,
  file_size_bytes INTEGER NOT NULL,
  page_count INTEGER NOT NULL,
  sha256 TEXT NOT NULL UNIQUE,
  ingest_status TEXT NOT NULL DEFAULT 'RECEIVED_NOT_STORED'
    CHECK (ingest_status IN ('RECEIVED_NOT_STORED','STORED_PRIVATE','HASH_MISMATCH','REJECTED')),
  private_object_key TEXT,
  received_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  notes TEXT
);

INSERT OR IGNORE INTO library_document
(document_id, title, document_type, language_codes, authors_json, contributors_json,
 publication_year, publisher, volume, isbn, source_repository_id, rights_status,
 rights_notes, access_scope, processing_status, canonical_sha256)
VALUES
(
 'classical-sushruta-samhita-vol-1',
 'The Sushruta Samhita, Volume I (English translation)',
 'CLASSICAL_TEXT', 'en,sa', '["Sushruta (traditional attribution)"]',
 '["Kunjalal Bhishagratna (translator/editor; as identified in the preface)"]',
 1907, NULL, 'I', NULL, 'USER_UPLOADS', 'UNKNOWN',
 'Preface is dated 1 December 1907 and identifies Kunjalal Bhishagratna. Confirm edition and applicable rights before public distribution or commercial reuse.',
 'PRIVATE', 'METADATA_REVIEW',
 '13996e95b68c143e6945f4ff327f58811554f689275bb3c7ce15570af086ab17'
),
(
 'classical-ashtanga-sangraha',
 'Ashtanga Sangraha',
 'CLASSICAL_TEXT', 'sa', '["Vagbhata (traditional attribution; edition details not yet verified)"]',
 '[]', NULL, NULL, NULL, NULL, 'USER_UPLOADS', 'UNKNOWN',
 'Scanned Sanskrit text. Publisher, editor, edition date and reuse rights have not yet been verified. Do not redistribute until reviewed.',
 'PRIVATE', 'METADATA_REVIEW',
 '03efad0748abadac64713a7c641eb09a629a8239efae5fa151be1aece4b66a1d'
),
(
 'classical-ashtanga-hrdaya-sutra-sthana-vidyanath',
 'Illustrated Astanga Hrdaya of Vagbhata: Sutra-Sthana, Text with English Translation and Appendices',
 'CLASSICAL_TEXT', 'sa,en', '["Vagbhata (traditional attribution)"]',
 '["Dr. R. Vidyanath (author of translation/commentary and appendices)","Prof. R. H. Singh (foreword)"]',
 2013, 'Chaukhamba Surbharati Prakashan', 'Sutra-Sthana', '978-93-82443-86-5',
 'USER_UPLOADS', 'ACCESS_ALLOWED_REUSE_RESTRICTED',
 'The scanned edition states First Edition 2013 and © All Rights Reserved; it prohibits reproduction without prior written publisher permission. Private reference only; do not redistribute or index full text for broader access without permission.',
 'PRIVATE', 'METADATA_REVIEW',
 '5f0d587adef97ff25fcaec99a9e08f2cae1bb33612e9747592f2fb4de8a9ea22'
);

INSERT OR IGNORE INTO library_upload_manifest
(upload_id, document_id, original_filename, file_size_bytes, page_count, sha256, ingest_status, notes)
VALUES
('upload-20261228-sushruta-v1', 'classical-sushruta-samhita-vol-1',
 'Ayurvedic Text The Sushruta Samhita Vol. I.pdf', 22000720, 661,
 '13996e95b68c143e6945f4ff327f58811554f689275bb3c7ce15570af086ab17',
 'RECEIVED_NOT_STORED', 'Scanned PDF; text extraction/OCR required. Page count and checksum verified locally.'),
('upload-20261228-ashtanga-sangraha', 'classical-ashtanga-sangraha',
 'Ashtanga Sangraha.pdf', 67586282, 742,
 '03efad0748abadac64713a7c641eb09a629a8239efae5fa151be1aece4b66a1d',
 'RECEIVED_NOT_STORED', 'Scanned Sanskrit PDF; OCR and edition metadata review required. Page count and checksum verified locally.'),
('upload-20261228-ashtanga-hrdaya', 'classical-ashtanga-hrdaya-sutra-sthana-vidyanath',
 'Astanga-hrdayam. Eng.pdf', 177939473, 579,
 '5f0d587adef97ff25fcaec99a9e08f2cae1bb33612e9747592f2fb4de8a9ea22',
 'RECEIVED_NOT_STORED', 'Searchable PDF. Page count and checksum verified locally; publisher rights restriction recorded.');

COMMIT;
