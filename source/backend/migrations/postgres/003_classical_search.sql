CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX IF NOT EXISTS idx_library_passage_classical_trgm ON library_passage USING gin (lower(translate(text_content,'āīūṛṝḷṅñṭḍṇśṣḥṃṁ','aiurrlnntdnsshmm')) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_library_section_locator_lower ON library_section (lower(source_locator) text_pattern_ops);
CREATE INDEX IF NOT EXISTS idx_library_passage_section ON library_passage(section_id);
