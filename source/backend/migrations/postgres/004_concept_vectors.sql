-- Derived sparse binary vectors. Populate separately after imports.
CREATE TABLE IF NOT EXISTS classical_vector (
    passage_id text PRIMARY KEY REFERENCES library_passage ON DELETE CASCADE,
    dimensions text[] NOT NULL,
    content_hash text NOT NULL
);
CREATE INDEX IF NOT EXISTS classical_vector_dimensions ON classical_vector USING gin(dimensions);
