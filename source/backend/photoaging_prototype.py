#!/usr/bin/env python3
"""
Stage 3 Working Prototype: Photoaging & Extracellular Matrix (ECM) Discovery Engine
Queries imppat_botanical_science.sqlite for MMP1, MMP2, MMP9, ELANE, and NFE2L2.
Strictly enforces:
  - Separation of Database Associations vs. Quantitative Experimental Measurements
  - Explicit organism, unit, and censored-value reporting
  - Zero inference of activation/inhibition directionality where absent
  - End-to-end traceable Plant -> Phytochemical -> Target -> Classical Reference dossier
"""

import os
import sqlite3
import pandas as pd

DB_PATH = "/working_dir/c_7569f9bba394112f/artifacts/file_generation/ttl=63d/output/imppat_botanical_science.sqlite"
TARGETS = ("MMP1", "MMP2", "MMP9", "ELANE", "NFE2L2")

def main():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    print("=" * 88)
    print("PHOTOAGING & ECM TARGET AUDIT (MMP1, MMP2, MMP9, ELANE, NFE2L2)")
    print("=" * 88)

    # 1. Per-target summary: DB associations vs Quantitative Bioactivity
    summary_q = """
    WITH db_assoc AS (
        SELECT mt.hgnc_symbol,
               COUNT(DISTINCT pta.inchikey) AS db_assoc_compounds
        FROM molecular_target mt
        JOIN phytochemical_target_association pta ON pta.target_id = mt.target_id
        WHERE mt.hgnc_symbol IN ('MMP1','MMP2','MMP9','ELANE','NFE2L2')
        GROUP BY mt.hgnc_symbol
    ),
    bio_stats AS (
        SELECT mt.hgnc_symbol,
               COUNT(DISTINCT br.bio_record_id) AS bio_records,
               COUNT(DISTINCT br.inchikey) AS bio_compounds_all,
               COUNT(DISTINCT CASE WHEN br.target_organism_norm = 'Homo sapiens' THEN br.inchikey END) AS bio_compounds_human,
               COUNT(DISTINCT CASE WHEN br.target_organism_norm != 'Homo sapiens' THEN br.inchikey END) AS bio_compounds_nonhuman,
               COUNT(bm.measurement_id) AS total_measurements,
               SUM(CASE WHEN bm.is_censored = 1 THEN 1 ELSE 0 END) AS censored_measurements,
               SUM(CASE WHEN bm.is_molar_unit = 0 THEN 1 ELSE 0 END) AS non_molar_measurements,
               COUNT(DISTINCT CASE WHEN br.target_organism_norm = 'Homo sapiens'
                                    AND bm.is_molar_unit = 1
                                    AND bm.is_censored = 0 THEN br.inchikey END) AS human_uncensored_molar_compounds
        FROM molecular_target mt
        LEFT JOIN bioactivity_record br ON br.mapped_target_id = mt.target_id
        LEFT JOIN bioactivity_measurement bm ON bm.bio_record_id = br.bio_record_id
        WHERE mt.hgnc_symbol IN ('MMP1','MMP2','MMP9','ELANE','NFE2L2')
        GROUP BY mt.hgnc_symbol
    )
    SELECT d.hgnc_symbol, d.db_assoc_compounds,
           b.bio_records, b.bio_compounds_human, b.bio_compounds_nonhuman,
           b.total_measurements, b.censored_measurements, b.non_molar_measurements,
           b.human_uncensored_molar_compounds
    FROM db_assoc d
    JOIN bio_stats b ON d.hgnc_symbol = b.hgnc_symbol
    ORDER BY d.hgnc_symbol;
    """
    df_sum = pd.read_sql_query(summary_q, conn)
    print(df_sum.to_string(index=False))

    # 2. Endpoint, Organism, and Censored/Non-Molar breakdown across the 5 targets
    print("\n--- DETAILED BIOACTIVITY BREAKDOWN BY TARGET, ORGANISM, ENDPOINT ---")
    detail_q = """
    SELECT mt.hgnc_symbol,
           br.target_organism_norm,
           bm.endpoint_type,
           COUNT(*) AS n_meas,
           SUM(bm.is_censored) AS n_censored,
           SUM(CASE WHEN bm.is_molar_unit = 0 THEN 1 ELSE 0 END) AS n_non_molar,
           GROUP_CONCAT(DISTINCT bm.unit_raw) AS units_observed
    FROM bioactivity_record br
    JOIN molecular_target mt ON mt.target_id = br.mapped_target_id
    JOIN bioactivity_measurement bm ON bm.bio_record_id = br.bio_record_id
    WHERE mt.hgnc_symbol IN ('MMP1','MMP2','MMP9','ELANE','NFE2L2')
    GROUP BY mt.hgnc_symbol, br.target_organism_norm, bm.endpoint_type
    ORDER BY mt.hgnc_symbol, br.target_organism_norm, bm.endpoint_type;
    """
    print(pd.read_sql_query(detail_q, conn).to_string(index=False))

    # 3. Top Human Uncensored Molar Candidates (Potency <= 10,000 nM / 10 uM) with MW <= 500 Da topical flag
    print("\n--- TOP HUMAN UNCENSORED MOLAR CANDIDATES (<= 10 uM, PHOTOAGING PANEL) ---")
    cand_q = """
    SELECT mt.hgnc_symbol AS target,
           ce.standardised_name AS compound,
           ce.inchikey,
           ce.approx_mw_da AS mw_da,
           CASE WHEN ce.approx_mw_da <= 500.0 THEN 'PASS_500Da' ELSE 'EXCEEDS_500Da' END AS topical_mw_flag,
           bm.endpoint_type,
           MIN(bm.value_nm_standardized) AS best_nm,
           GROUP_CONCAT(DISTINCT bm.raw_value_string) AS raw_values,
           br.source_raw,
           COUNT(DISTINCT ppa.plant_id) AS n_plants
    FROM bioactivity_record br
    JOIN molecular_target mt ON mt.target_id = br.mapped_target_id
    JOIN bioactivity_measurement bm ON bm.bio_record_id = br.bio_record_id
    JOIN chemical_entity ce ON ce.inchikey = br.inchikey
    JOIN plant_phytochemical_association ppa ON ppa.inchikey = ce.inchikey
    WHERE mt.hgnc_symbol IN ('MMP1','MMP2','MMP9','ELANE','NFE2L2')
      AND br.target_organism_norm = 'Homo sapiens'
      AND bm.is_molar_unit = 1
      AND bm.is_censored = 0
      AND bm.value_nm_standardized <= 10000.0
    GROUP BY mt.hgnc_symbol, ce.inchikey, bm.endpoint_type, br.source_raw
    ORDER BY mt.hgnc_symbol, best_nm ASC;
    """
    df_cand = pd.read_sql_query(cand_q, conn)
    print(f"Found {len(df_cand)} target-compound-endpoint rows (<= 10 uM, human, uncensored molar):")
    print(df_cand.head(25).to_string(index=False))

    # 4. Multi-target photoaging hits (human uncensored molar <= 10 uM across >= 2 of the 5 targets)
    print("\n--- MULTI-TARGET PHOTOAGING HITS (HUMAN UNCENSORED <= 10 uM, >= 2 TARGETS) ---")
    multi_q = """
    SELECT ce.standardised_name AS compound,
           ce.inchikey,
           ce.approx_mw_da AS mw_da,
           COUNT(DISTINCT mt.hgnc_symbol) AS n_targets,
           GROUP_CONCAT(DISTINCT mt.hgnc_symbol) AS targets_hit,
           COUNT(DISTINCT ppa.plant_id) AS n_plants
    FROM bioactivity_record br
    JOIN molecular_target mt ON mt.target_id = br.mapped_target_id
    JOIN bioactivity_measurement bm ON bm.bio_record_id = br.bio_record_id
    JOIN chemical_entity ce ON ce.inchikey = br.inchikey
    JOIN plant_phytochemical_association ppa ON ppa.inchikey = ce.inchikey
    WHERE mt.hgnc_symbol IN ('MMP1','MMP2','MMP9','ELANE','NFE2L2')
      AND br.target_organism_norm = 'Homo sapiens'
      AND bm.is_molar_unit = 1
      AND bm.is_censored = 0
      AND bm.value_nm_standardized <= 10000.0
    GROUP BY ce.inchikey
    HAVING COUNT(DISTINCT mt.hgnc_symbol) >= 2
    ORDER BY n_targets DESC, n_plants DESC;
    """
    print(pd.read_sql_query(multi_q, conn).to_string(index=False))

    # 5. Extract ONE fully traceable end-to-end record (Plant -> API/AFI -> Phytochemical -> Target -> Bioactivity)
    print("\n" + "=" * 88)
    print("SAMPLE TRACEABLE RECORD (ZERO FABRICATED LINKS)")
    print("=" * 88)
    trace_q = """
    SELECT ce.inchikey, ce.standardised_name, ce.molecular_formula, ce.approx_mw_da,
           ipa.imppat_phyid, ipa.pubchem_cid, ipa.chembl_id,
           p.plant_id, p.scientific_name, pp.plant_part_norm,
           mt.hgnc_symbol, mt.ensembl_gene_id, mt.entrez_gene_id,
           br.uniprot_id_raw, br.target_name_raw, br.target_organism_norm, br.source_raw,
           bm.endpoint_type, bm.raw_value_string, bm.value_nm_standardized, bm.is_censored,
           shf.formulation_id AS api_id, shf.formulation_name_original AS api_name,
           shf.therapeutic_uses_std AS api_uses,
           sr.source_identifier AS api_isbn
    FROM bioactivity_record br
    JOIN molecular_target mt ON mt.target_id = br.mapped_target_id
    JOIN bioactivity_measurement bm ON bm.bio_record_id = br.bio_record_id
    JOIN chemical_entity ce ON ce.inchikey = br.inchikey
    JOIN imppat_phytochemical_alias ipa ON ipa.imppat_phyid = br.imppat_phyid
    JOIN plant_phytochemical_association ppa ON ppa.imppat_phyid = ipa.imppat_phyid
    JOIN plant p ON p.plant_id = ppa.plant_id
    JOIN plant_part pp ON pp.plant_part_id = ppa.plant_part_id
    JOIN single_herbal_formulation shf ON shf.plant_id = p.plant_id
    JOIN formulation_reference fr ON fr.formulation_id = shf.formulation_id AND fr.formulation_type = 'SINGLE_API'
    JOIN source_reference sr ON sr.source_ref_id = fr.source_ref_id
    WHERE mt.hgnc_symbol = 'ELANE'
      AND br.target_organism_norm = 'Homo sapiens'
      AND bm.is_molar_unit = 1
      AND bm.is_censored = 0
      AND bm.value_nm_standardized <= 5000.0
      AND ce.approx_mw_da <= 500.0
      AND pp.plant_part_norm != 'UNSPECIFIED'
    ORDER BY bm.value_nm_standardized ASC
    LIMIT 3;
    """
    df_trace = pd.read_sql_query(trace_q, conn)
    for idx, r in df_trace.iterrows():
        print(f"\n[Traceable Candidate #{idx+1}]")
        for col in df_trace.columns:
            print(f"  {col:25s}: {r[col]}")

    conn.close()

if __name__ == "__main__":
    main()
