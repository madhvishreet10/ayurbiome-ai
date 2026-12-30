CREATE TABLE IF NOT EXISTS library_reviewed_study_outcome (
    outcome_id text PRIMARY KEY,
    document_id text NOT NULL REFERENCES library_document(document_id),
    source_locator text NOT NULL CHECK (length(trim(source_locator)) > 0),
    reviewer_id text NOT NULL CHECK (length(trim(reviewer_id)) > 0),
    review_status text NOT NULL DEFAULT 'DRAFT' CHECK (review_status IN ('DRAFT','VERIFIED','REJECTED')),
    design text NOT NULL CHECK (design IN ('SYSTEMATIC_REVIEW','RCT','NONRANDOMIZED','OBSERVATIONAL','CASE_REPORT','ANIMAL','IN_VITRO','OTHER')),
    population text NOT NULL,
    intervention text NOT NULL,
    comparator text NOT NULL,
    outcome text NOT NULL,
    timepoint text NOT NULL,
    direction text NOT NULL CHECK (direction IN ('BENEFIT','HARM','NO_CLEAR_EFFECT','UNCERTAIN')),
    limitations text NOT NULL,
    risk_of_bias text NOT NULL DEFAULT 'NOT_ASSESSED',
    reviewed_at timestamptz,
    CHECK (review_status <> 'VERIFIED' OR reviewed_at IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS idx_reviewed_study_document ON library_reviewed_study_outcome(document_id);
