-- AyurBiome Research Intelligence extension.
-- Mechanisms are intentionally curated-only: no inferred mechanism is inserted automatically.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS biological_mechanism (
  mechanism_id TEXT PRIMARY KEY,
  mechanism_name TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL,
  organism_scope TEXT NOT NULL DEFAULT 'UNSPECIFIED',
  status TEXT NOT NULL CHECK(status IN ('CURATED','HYPOTHESIS')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS target_mechanism_evidence (
  target_id INTEGER NOT NULL REFERENCES molecular_target(target_id),
  mechanism_id TEXT NOT NULL REFERENCES biological_mechanism(mechanism_id),
  evidence_code TEXT NOT NULL REFERENCES evidence_category(evidence_code),
  source_ref_id INTEGER REFERENCES source_reference(source_ref_id),
  citation_text TEXT,
  source_url TEXT,
  curator_note TEXT NOT NULL,
  CHECK(source_ref_id IS NOT NULL OR (citation_text IS NOT NULL AND source_url IS NOT NULL)),
  PRIMARY KEY(target_id, mechanism_id, evidence_code, citation_text)
);

CREATE TABLE IF NOT EXISTS research_gap (
  gap_id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject_type TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  gap_code TEXT NOT NULL,
  description TEXT NOT NULL,
  priority TEXT NOT NULL DEFAULT 'MEDIUM' CHECK(priority IN ('LOW','MEDIUM','HIGH')),
  status TEXT NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN','IN_REVIEW','RESOLVED')),
  source_ref_id INTEGER REFERENCES source_reference(source_ref_id),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(subject_type, subject_id, gap_code)
);

CREATE INDEX IF NOT EXISTS idx_tme_target ON target_mechanism_evidence(target_id);
CREATE INDEX IF NOT EXISTS idx_gap_subject ON research_gap(subject_type, subject_id);
