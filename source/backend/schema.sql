-- =============================================================================
-- STAGE 2 SCIENTIFIC DATA ARCHITECTURE: BOTANICAL SCIENCE & ECM RESEARCH DB
-- Target RDBMS: SQLite 3 (PostgreSQL-portable standard SQL)
-- Primary Source: 7 IMPPAT 3.0 TSV files (Plant_Information_IMPPAT.tsv deferred)
-- Design Principle: Canonical InChIKey deduplication, strict evidence-tier
-- separation, raw-value preservation, and zero fabricated links/citations.
-- =============================================================================

PRAGMA foreign_keys = ON;

-- -----------------------------------------------------------------------------
-- 0. EVIDENCE & PROVENANCE GOVERNANCE
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS evidence_category (
    evidence_code       TEXT PRIMARY KEY,
    display_name        TEXT NOT NULL UNIQUE,
    evidence_rank       INTEGER NOT NULL, -- Ordering is categorical/contextual, NOT interchangeable
    is_experimental     INTEGER NOT NULL CHECK (is_experimental IN (0, 1)),
    proves_cosmetic_efficacy INTEGER NOT NULL CHECK (proves_cosmetic_efficacy IN (0, 1)),
    description         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_reference (
    source_ref_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type         TEXT NOT NULL, -- 'DATABASE', 'ISBN_MONOGAPH', 'IMPPAT_FILE'
    source_identifier   TEXT NOT NULL UNIQUE, -- e.g. 'ChEMBL', 'ISBN:9788190115131', 'IMPPAT3_TSV'
    source_title        TEXT,
    notes               TEXT
);

-- -----------------------------------------------------------------------------
-- 1. BOTANICAL IDENTITY (Deferred full taxonomy until Plant_Information_IMPPAT.tsv)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS plant (
    plant_id            TEXT PRIMARY KEY, -- IMPPAT3_PLTID... or 'UNMAPPED_NAME:<binomial>'
    scientific_name     TEXT NOT NULL,
    scientific_name_norm TEXT NOT NULL UNIQUE,
    has_imppat_plant_id INTEGER NOT NULL CHECK (has_imppat_plant_id IN (0, 1)),
    taxonomy_status     TEXT NOT NULL DEFAULT 'PENDING_PLANT_INFO_TSV',
    created_from_file   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plant_part (
    plant_part_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_part_norm     TEXT NOT NULL UNIQUE -- e.g. 'root', 'leaf', 'UNSPECIFIED'
);

-- -----------------------------------------------------------------------------
-- 2. CHEMICAL STRUCTURES & PHYTOCHEMICALS (Canonical InChIKey Deduplication)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chemical_entity (
    inchikey            TEXT PRIMARY KEY, -- Canonical deduplication key
    inchi               TEXT NOT NULL,
    canonical_smiles    TEXT NOT NULL,
    deep_smiles         TEXT,
    standardised_name   TEXT NOT NULL,
    scaffold_graph      TEXT,
    scaffold_node       TEXT,
    scaffold_bond       TEXT,
    functional_groups   TEXT,
    molecular_formula   TEXT,             -- Parsed from InChI layer 2
    approx_mw_da        REAL,             -- Computed from formula (isotopic avg)
    duplicate_phyid_count INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS imppat_phytochemical_alias (
    imppat_phyid        TEXT PRIMARY KEY, -- Preserves all 18,314 original PHYIDs
    inchikey            TEXT NOT NULL REFERENCES chemical_entity(inchikey),
    reference_identifier TEXT NOT NULL,   -- CID_ / CHEMSPIDER_ / CAS_ / DRAWN_ / CHEBI_
    phytochemical_name_raw TEXT NOT NULL,
    synonymous_names    TEXT,
    pubchem_cid         TEXT,
    chembl_id           TEXT,
    chebi_id            TEXT,
    zinc_id             TEXT,
    fdasrs_id           TEXT,
    surechembl_id       TEXT,
    molport_id          TEXT
);

CREATE INDEX IF NOT EXISTS idx_alias_inchikey ON imppat_phytochemical_alias(inchikey);

-- -----------------------------------------------------------------------------
-- 3. PLANT-PHYTOCHEMICAL ASSOCIATIONS (Junction Table + Provenance)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS plant_phytochemical_association (
    assoc_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_id            TEXT NOT NULL REFERENCES plant(plant_id),
    plant_part_id       INTEGER NOT NULL REFERENCES plant_part(plant_part_id),
    imppat_phyid        TEXT NOT NULL REFERENCES imppat_phytochemical_alias(imppat_phyid),
    inchikey            TEXT NOT NULL REFERENCES chemical_entity(inchikey),
    reference_identifier_raw TEXT NOT NULL, -- Chemical ref from IMPPAT (NOT a botanical PMID)
    evidence_code       TEXT NOT NULL REFERENCES evidence_category(evidence_code),
    concentration_known INTEGER NOT NULL DEFAULT 0 CHECK (concentration_known IN (0, 1)),
    literature_citation_known INTEGER NOT NULL DEFAULT 0 CHECK (literature_citation_known IN (0, 1)),
    source_file         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ppa_plant ON plant_phytochemical_association(plant_id);
CREATE INDEX IF NOT EXISTS idx_ppa_inchikey ON plant_phytochemical_association(inchikey);
CREATE INDEX IF NOT EXISTS idx_ppa_phyid ON plant_phytochemical_association(imppat_phyid);

-- -----------------------------------------------------------------------------
-- 4. MOLECULAR TARGETS & IDENTIFIER CROSSWALKS
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS molecular_target (
    target_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    hgnc_symbol         TEXT NOT NULL UNIQUE,
    ensembl_gene_id     TEXT,
    entrez_gene_id      TEXT,
    organism_norm       TEXT NOT NULL DEFAULT 'Homo sapiens'
);

CREATE TABLE IF NOT EXISTS target_identifier_crosswalk (
    crosswalk_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    target_id           INTEGER NOT NULL REFERENCES molecular_target(target_id),
    uniprot_id          TEXT,
    target_name_pattern TEXT,
    organism_norm       TEXT NOT NULL,
    mapping_basis       TEXT NOT NULL, -- e.g. 'CURATED_HUMAN_UNIPROT_SWISSPROT', 'COMPLEX_NAME_MATCH'
    is_human_ortholog   INTEGER NOT NULL CHECK (is_human_ortholog IN (0, 1)),
    research_scope      TEXT           -- e.g. 'PHOTOAGING_ECM_PHASE1'
);

CREATE INDEX IF NOT EXISTS idx_xwalk_uniprot ON target_identifier_crosswalk(uniprot_id);

CREATE TABLE IF NOT EXISTS phytochemical_target_association (
    pta_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    imppat_phyid        TEXT NOT NULL REFERENCES imppat_phytochemical_alias(imppat_phyid),
    inchikey            TEXT NOT NULL REFERENCES chemical_entity(inchikey),
    target_id           INTEGER NOT NULL REFERENCES molecular_target(target_id),
    source_databases_raw TEXT NOT NULL, -- e.g. 'ChEMBL | NPASS'
    evidence_code       TEXT NOT NULL REFERENCES evidence_category(evidence_code),
    directionality_known INTEGER NOT NULL DEFAULT 0 CHECK (directionality_known IN (0, 1)),
    source_file         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pta_target ON phytochemical_target_association(target_id);
CREATE INDEX IF NOT EXISTS idx_pta_inchikey ON phytochemical_target_association(inchikey);

-- -----------------------------------------------------------------------------
-- 5. QUANTITATIVE BIOACTIVITY (Raw Records + Atomic Parsed Measurements)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bioactivity_record (
    bio_record_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    imppat_phyid        TEXT NOT NULL REFERENCES imppat_phytochemical_alias(imppat_phyid),
    inchikey            TEXT NOT NULL REFERENCES chemical_entity(inchikey),
    target_name_raw     TEXT NOT NULL,
    target_name_norm    TEXT NOT NULL,
    target_organism_raw TEXT,
    target_organism_norm TEXT NOT NULL, -- 'Homo sapiens', 'Rattus norvegicus', 'UNSPECIFIED', etc.
    uniprot_id_raw      TEXT,
    mapped_target_id    INTEGER REFERENCES molecular_target(target_id), -- NULL if unmapped/non-human
    source_raw          TEXT NOT NULL,
    assay_description_known INTEGER NOT NULL DEFAULT 0, -- IMPPAT Bioactivity TSV lacks assay metadata
    evidence_code       TEXT NOT NULL REFERENCES evidence_category(evidence_code)
);

CREATE INDEX IF NOT EXISTS idx_biorec_uniprot ON bioactivity_record(uniprot_id_raw);
CREATE INDEX IF NOT EXISTS idx_biorec_target ON bioactivity_record(mapped_target_id);
CREATE INDEX IF NOT EXISTS idx_biorec_inchikey ON bioactivity_record(inchikey);

CREATE TABLE IF NOT EXISTS bioactivity_measurement (
    measurement_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    bio_record_id       INTEGER NOT NULL REFERENCES bioactivity_record(bio_record_id),
    endpoint_type       TEXT NOT NULL CHECK (endpoint_type IN ('IC50', 'Ki', 'Kd', 'EC50')),
    raw_value_string    TEXT NOT NULL,     -- Preserves exact original token
    operator_norm       TEXT NOT NULL,     -- '=', '>', '>=', '<', '<=', '~', '>>', 'UNPARSED'
    is_censored         INTEGER NOT NULL CHECK (is_censored IN (0, 1)),
    numeric_value_raw   REAL,
    unit_raw            TEXT,
    is_molar_unit       INTEGER NOT NULL CHECK (is_molar_unit IN (0, 1)),
    value_nm_standardized REAL,            -- Populated ONLY for mathematically convertible molar units
    parse_status        TEXT NOT NULL      -- 'OK_MOLAR', 'OK_NON_MOLAR', 'UNPARSED'
);

CREATE INDEX IF NOT EXISTS idx_biomeas_record ON bioactivity_measurement(bio_record_id);

-- -----------------------------------------------------------------------------
-- 6. THERAPEUTIC USES & CLASSICAL FORMULATIONS (API & AFI)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS therapeutic_use (
    tpu_id              TEXT PRIMARY KEY, -- IMPPAT3_TPUID...
    therapeutic_use_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plant_therapeutic_use (
    ptu_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_id            TEXT NOT NULL REFERENCES plant(plant_id),
    plant_part_id       INTEGER NOT NULL REFERENCES plant_part(plant_part_id),
    tpu_id              TEXT NOT NULL REFERENCES therapeutic_use(tpu_id),
    evidence_code       TEXT NOT NULL REFERENCES evidence_category(evidence_code),
    source_file         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS single_herbal_formulation (
    formulation_id      TEXT PRIMARY KEY, -- API000001...
    formulation_name_original TEXT NOT NULL,
    ingredient_name_original TEXT NOT NULL,
    plant_part_original TEXT,
    therapeutic_uses_original TEXT,
    ingredient_name_std TEXT NOT NULL,
    plant_id            TEXT REFERENCES plant(plant_id),
    plant_part_id       INTEGER REFERENCES plant_part(plant_part_id),
    therapeutic_uses_std TEXT,
    evidence_code       TEXT NOT NULL REFERENCES evidence_category(evidence_code)
);

CREATE TABLE IF NOT EXISTS polyherbal_formulation (
    formulation_id      TEXT PRIMARY KEY, -- AFI000001...
    formulation_name_original TEXT NOT NULL,
    therapeutic_uses_original TEXT,
    therapeutic_uses_std TEXT,
    evidence_code       TEXT NOT NULL REFERENCES evidence_category(evidence_code)
);

CREATE TABLE IF NOT EXISTS polyherbal_ingredient (
    poly_ing_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    formulation_id      TEXT NOT NULL REFERENCES polyherbal_formulation(formulation_id),
    ingredient_name_original TEXT NOT NULL,
    plant_part_original TEXT,
    ingredient_name_std TEXT NOT NULL,
    plant_id            TEXT REFERENCES plant(plant_id), -- NULL for non-plant (mineral/water/animal) ingredients
    plant_part_id       INTEGER REFERENCES plant_part(plant_part_id)
);

CREATE TABLE IF NOT EXISTS formulation_therapeutic_use (
    formulation_type    TEXT NOT NULL CHECK (formulation_type IN ('SINGLE_API', 'POLY_AFI')),
    formulation_id      TEXT NOT NULL,
    tpu_id              TEXT NOT NULL REFERENCES therapeutic_use(tpu_id),
    PRIMARY KEY (formulation_type, formulation_id, tpu_id)
);

CREATE TABLE IF NOT EXISTS formulation_reference (
    formulation_type    TEXT NOT NULL CHECK (formulation_type IN ('SINGLE_API', 'POLY_AFI')),
    formulation_id      TEXT NOT NULL,
    source_ref_id       INTEGER NOT NULL REFERENCES source_reference(source_ref_id),
    PRIMARY KEY (formulation_type, formulation_id, source_ref_id)
);

-- -----------------------------------------------------------------------------
-- 7. RESERVED CLINICAL / COSMETIC EVIDENCE TABLE (Explicitly 0 rows in IMPPAT 3.0)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS human_cosmetic_clinical_study (
    study_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    inchikey            TEXT REFERENCES chemical_entity(inchikey),
    plant_id            TEXT REFERENCES plant(plant_id),
    study_design        TEXT NOT NULL, -- e.g. 'DOUBLE_BLIND_RCT', 'SPLIT_FACE_INSTRUMENTAL'
    endpoint_measured   TEXT NOT NULL, -- e.g. 'TEWL', 'Cutometer_R2', 'VISIA_wrinkle_depth'
    sample_size_n       INTEGER,
    duration_weeks      REAL,
    formulation_conc_pct REAL,
    citation_doi_pmid   TEXT NOT NULL,
    evidence_code       TEXT NOT NULL REFERENCES evidence_category(evidence_code)
);

-- -----------------------------------------------------------------------------
-- 8. QUALITY CONTROL AUDIT LOG
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS qc_audit_metric (
    qc_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    check_category      TEXT NOT NULL,
    check_name          TEXT NOT NULL,
    metric_value        TEXT NOT NULL,
    status              TEXT NOT NULL CHECK (status IN ('PASS', 'WARN', 'GAP_FLAGGED')),
    details             TEXT
);
