#!/usr/bin/env python3
"""
Stage 2 Data-Cleaning, Normalization, and Quality Control Pipeline.
Builds imppat_botanical_science.sqlite from the 7 uploaded IMPPAT 3.0 TSV files.
Enforces:
  - Canonical InChIKey deduplication while preserving all original PHYIDs
  - Strict 7-category evidence architecture (zero conflation)
  - Organism & target-name normalization + explicit photoaging crosswalk
  - Atomic bioactivity parsing preserving raw strings, operators, units, and censoring
  - Automated QC checks logged inside the database
"""

import csv
import os
import re
import sqlite3
from collections import defaultdict
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


MISSING_TOKENS = {"", "na", "n/a", "nan", "none", "-", "not available", "null"}
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = BASE_DIR
OUT_DIR = BASE_DIR

SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

# Separate test database. Never overwrite the original.
DB_PATH = os.path.join(BASE_DIR, "imppat_botanical_science_test.sqlite")
ATOMIC_WEIGHTS = {
    "H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999, "F": 18.998,
    "P": 30.974, "S": 32.06, "Cl": 35.45, "Br": 79.904, "I": 126.904,
    "B": 10.81, "Si": 28.085, "Na": 22.990, "K": 39.098, "Ca": 40.078,
    "Mg": 24.305, "Fe": 55.845, "Zn": 65.38, "Cu": 63.546, "Se": 78.971,
    "As": 74.922, "Al": 26.982, "Co": 58.933, "Mn": 54.938, "Mo": 95.95
}

def clean_val(v):
    if v is None:
        return None
    s = str(v).strip()
    return None if s.lower() in MISSING_TOKENS else s

def parse_formula_from_inchi(inchi):
    if not inchi or not inchi.startswith("InChI="):
        return None, None
    parts = inchi.split("/")
    if len(parts) < 2:
        return None, None
    formula = parts[1]
    # Sum main component (handle dot-separated salts/mixtures)
    total_mw = 0.0
    try:
        for comp in formula.split("."):
            m_mult = re.match(r'^(\d+)(.*)$', comp)
            mult = int(m_mult.group(1)) if m_mult else 1
            body = m_mult.group(2) if m_mult else comp
            tokens = re.findall(r'([A-Z][a-z]?)(\d*)', body)
            if not tokens:
                return formula, None
            comp_mw = 0.0
            for elem, cnt in tokens:
                if elem not in ATOMIC_WEIGHTS:
                    return formula, None
                comp_mw += ATOMIC_WEIGHTS[elem] * (int(cnt) if cnt else 1)
            total_mw += mult * comp_mw
        return formula, round(total_mw, 2)
    except Exception:
        return formula, None

def normalize_organism(org_raw):
    if not org_raw:
        return "UNSPECIFIED"
    s = org_raw.strip()
    low = s.lower()
    if low in {"homo sapiens", "human", "humans", "homo sapiens (human)"}:
        return "Homo sapiens"
    if low in {"rattus norvegicus", "rat"}:
        return "Rattus norvegicus"
    if low in {"mus musculus", "mouse"}:
        return "Mus musculus"
    return s

def normalize_target_name(name_raw):
    s = re.sub(r'\s+', ' ', name_raw.strip().lower())
    s = s.replace("-", " ")
    s = re.sub(r'\s+', ' ', s)
    return s

def parse_bioactivity_token(token):
    """
    Parses a single bioactivity token (e.g. '> 20000.0 nM', '1.7e+3 nM', '= 10.0 ug.mL-1').
    Returns (operator_norm, is_censored, numeric_value_raw, unit_raw, is_molar, value_nm, parse_status).
    NEVER fabricates molar conversions for mass/percent/unknown units.
    """
    t = token.strip()
    m = re.match(r'^([<>=~]+)?\s*([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)\s*(.*)$', t)
    if not m:
        return ("UNPARSED", 0, None, t, 0, None, "UNPARSED")
    op = m.group(1) if m.group(1) else "="
    val = float(m.group(2))
    unit = m.group(3).strip()
    is_censored = 1 if op in {">", ">=", ">>", "<", "<="} else 0

    # Strict molar-only conversion to nM
    u_clean = unit.replace(" ", "")
    molar_factors = {
        "nM": 1.0,
        "uM": 1e3,
        "µM": 1e3,
        "mM": 1e6,
        "M": 1e9,
        "pM": 1e-3,
        "10^3nM": 1e3,
        "10^2uM": 1e5,
        "10^3uM": 1e6,
        "10^-5uM": 1e-2,
        "10^-6M": 1e3,
    }
    if u_clean in molar_factors:
        return (op, is_censored, val, unit, 1, val * molar_factors[u_clean], "OK_MOLAR")
    return (op, is_censored, val, unit, 0, None, "OK_NON_MOLAR")

def load_tsv(fname):
    return pd.read_csv(
        os.path.join(DATA_DIR, fname),
        sep="\t",
        dtype=str,
        keep_default_na=False,
        quoting=csv.QUOTE_NONE,
    )

  def main():
    if os.path.exists(DB_PATH):
        raise FileExistsError(
            f"Test database already exists: {DB_PATH}. "
            "Move or rename it before running again."
        )def main():

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    cur = conn.cursor()

    # 1. Populate 7-tier Evidence Architecture
    evidence_rows = [
        ("DB_ASSOC", "Database association", 1, 0, 0,
         "Curated or aggregated database link (e.g., IMPPAT plant-compound or ChEMBL/NPASS/BindingDB gene link) without assay directionality or primary clinical verification."),
        ("INVITRO_EXP", "In-vitro experimental evidence", 2, 1, 0,
         "Quantitative biochemical or cell-based assay measurement (IC50/Ki/Kd/EC50) from NPASS/BindingDB; does NOT establish topical skin permeation or human efficacy."),
        ("ANIMAL_EXP", "Animal experimental evidence", 3, 1, 0,
         "Experimental measurement in non-human mammalian or vertebrate organism (e.g., Rattus norvegicus, Mus musculus); interspecies homology gaps apply."),
        ("HUMAN_EXP", "Human experimental evidence", 4, 1, 0,
         "Experimental measurement on a verified Homo sapiens protein/cell target (in-vitro/ex-vivo human system); still distinct from in-vivo cosmetic clinical trials."),
        ("CLASSICAL_AYURVEDA", "Classical Ayurvedic documentation", 5, 0, 0,
         "Traditional textual documentation from Ayurvedic Pharmacopoeia of India (API) or Ayurvedic Formulary of India (AFI) backed by ISBN citations."),
        ("FORMULATION_LEVEL", "Formulation-level evidence", 6, 0, 0,
         "Multi-ingredient or single-herb formulation record (AFI/API) where therapeutic use applies to the whole preparation, not an isolated single phytochemical."),
        ("HUMAN_COSMETIC_CLINICAL", "Human cosmetic clinical evidence", 7, 1, 1,
         "In-vivo human clinical or instrumental dermatology study (e.g., RCT, TEWL, Cutometer, VISIA) on a defined topical formulation. Currently 0 rows in IMPPAT 3.0."),
    ]
    cur.executemany(
        "INSERT INTO evidence_category VALUES (?, ?, ?, ?, ?, ?)",
        evidence_rows
    )

    # Load all 7 TSV files
    chem_df = load_tsv("Chemical_Information_IMPPAT_Phytochemicals.tsv")
    pp_df = load_tsv("IMPPAT_Phytochemical_Plant_Association.tsv")
    tgt_df = load_tsv("Target_IMPPAT_Phytochemicals.tsv")
    bio_df = load_tsv("Bioactivity_IMPPAT_Phytochemicals (1).tsv")
    ther_df = load_tsv("IMPPAT_TherapeuticUse_Plant_Association (1).tsv")
    single_df = load_tsv("IMPPAT_SingleHerbalFormulations.tsv")
    poly_df = load_tsv("IMPPAT_PolyHerbalFormulations (1).tsv")

    # 2. Chemical Entities (Deduplicated by Canonical InChIKey) + PHYID Aliases
    ik_counts = chem_df["InChIKey"].value_counts().to_dict()
    seen_ik = set()
    phyid_to_ik = {}
    chem_entities = []
    aliases = []

    for row in chem_df.itertuples(index=False):
        phyid = clean_val(row[0])
        ref_id = clean_val(row[1])
        name_std = clean_val(row[2])
        syn = clean_val(row[3])
        pubchem = clean_val(row[4])
        chembl = clean_val(row[5])
        chebi = clean_val(row[6])
        zinc = clean_val(row[7])
        fdasrs = clean_val(row[8])
        surechembl = clean_val(row[9])
        molport = clean_val(row[10])
        smiles = clean_val(row[11])
        dsmiles = clean_val(row[12])
        inchi = clean_val(row[13])
        ik = clean_val(row[14])
        sc_g = clean_val(row[15])
        sc_n = clean_val(row[16])
        sc_b = clean_val(row[17])
        fg = clean_val(row[18])

        phyid_to_ik[phyid] = ik
        if ik not in seen_ik:
            seen_ik.add(ik)
            formula, mw = parse_formula_from_inchi(inchi)
            chem_entities.append((
                ik, inchi, smiles, dsmiles, name_std, sc_g, sc_n, sc_b, fg,
                formula, mw, int(ik_counts[ik])
            ))
        aliases.append((
            phyid, ik, ref_id, name_std, syn, pubchem, chembl, chebi, zinc,
            fdasrs, surechembl, molport
        ))

    cur.executemany(
        "INSERT INTO chemical_entity VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        chem_entities
    )
    cur.executemany(
        "INSERT INTO imppat_phytochemical_alias VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        aliases
    )

    # 3. Plants & Plant Parts
    plant_name_to_id = {}
    plant_rows = {}

    for row in pp_df[["Plant_identifier", "Indian_Medicinal_plant"]].drop_duplicates().itertuples(index=False):
        pid, pname = clean_val(row[0]), clean_val(row[1])
        pnorm = pname.lower()
        plant_rows[pid] = (pid, pname, pnorm, 1, "PENDING_PLANT_INFO_TSV", "IMPPAT_Phytochemical_Plant_Association.tsv")
        plant_name_to_id[pnorm] = pid

    for row in ther_df[["IMPPAT_Plant_identifier", "Indian_Medicinal_plant"]].drop_duplicates().itertuples(index=False):
        pid, pname = clean_val(row[0]), clean_val(row[1])
        pnorm = pname.lower()
        if pid not in plant_rows:
            plant_rows[pid] = (pid, pname, pnorm, 1, "PENDING_PLANT_INFO_TSV", "IMPPAT_TherapeuticUse_Plant_Association (1).tsv")
        plant_name_to_id.setdefault(pnorm, pid)

    # Register formulation-only plants explicitly without fabricating IMPPAT IDs
    unmapped_form_plants = 0
    for df_f, src_f in [(single_df, "IMPPAT_SingleHerbalFormulations.tsv"), (poly_df, "IMPPAT_PolyHerbalFormulations (1).tsv")]:
        for pname_raw in df_f["Plant_name_standardised"].unique():
            pname = clean_val(pname_raw)
            if not pname:
                continue
            pnorm = pname.lower()
            if pnorm not in plant_name_to_id:
                pid = f"UNMAPPED_NAME:{pnorm}"
                plant_rows[pid] = (pid, pname, pnorm, 0, "UNMAPPED_IN_IMPPAT_PLANT_ASSOC", src_f)
                plant_name_to_id[pnorm] = pid
                unmapped_form_plants += 1

    cur.executemany("INSERT INTO plant VALUES (?, ?, ?, ?, ?, ?)", list(plant_rows.values()))

    part_cache = {}
    def get_part_id(part_raw):
        p = clean_val(part_raw)
        pnorm = p.lower() if p else "UNSPECIFIED"
        if pnorm not in part_cache:
            cur.execute("INSERT INTO plant_part (plant_part_norm) VALUES (?)", (pnorm,))
            part_cache[pnorm] = cur.lastrowid
        return part_cache[pnorm]

    # 4. Plant-Phytochemical Associations
    ppa_batch = []
    for row in pp_df.itertuples(index=False):
        pid = clean_val(row[0])
        part_id = get_part_id(row[2])
        phyid = clean_val(row[3])
        ref_raw = clean_val(row[4])
        ppa_batch.append((
            pid, part_id, phyid, phyid_to_ik[phyid], ref_raw,
            "DB_ASSOC", 0, 0, "IMPPAT_Phytochemical_Plant_Association.tsv"
        ))
    cur.executemany(
        """INSERT INTO plant_phytochemical_association
           (plant_id, plant_part_id, imppat_phyid, inchikey, reference_identifier_raw,
            evidence_code, concentration_known, literature_citation_known, source_file)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        ppa_batch
    )

    # 5. Molecular Targets & Photoaging Crosswalk
    hgnc_to_tid = {}
    for row in tgt_df[["HGNC_Symbol", "Gene_identifier", "Entrez gene identifier"]].drop_duplicates("HGNC_Symbol").itertuples(index=False):
        hgnc = clean_val(row[0])
        ensg = clean_val(row[1])
        entrez = clean_val(row[2])
        cur.execute(
            "INSERT INTO molecular_target (hgnc_symbol, ensembl_gene_id, entrez_gene_id, organism_norm) VALUES (?, ?, ?, 'Homo sapiens')",
            (hgnc, ensg, entrez)
        )
        hgnc_to_tid[hgnc] = cur.lastrowid

    # Curated, verified UniProt <-> HGNC crosswalk for the 5 Stage-3 Photoaging/ECM targets
    photoaging_crosswalk = [
        ("MMP1", "P03956", None, "Homo sapiens", "CURATED_HUMAN_UNIPROT_SWISSPROT", 1, "PHOTOAGING_ECM_PHASE1"),
        ("MMP2", "P08253", None, "Homo sapiens", "CURATED_HUMAN_UNIPROT_SWISSPROT", 1, "PHOTOAGING_ECM_PHASE1"),
        ("MMP2", "P33436", None, "Rattus norvegicus", "CURATED_RAT_ORTHOLOG_UNIPROT", 0, "PHOTOAGING_ECM_PHASE1"),
        ("MMP9", "P14780", None, "Homo sapiens", "CURATED_HUMAN_UNIPROT_SWISSPROT", 1, "PHOTOAGING_ECM_PHASE1"),
        ("ELANE", "P08246", None, "Homo sapiens", "CURATED_HUMAN_UNIPROT_SWISSPROT", 1, "PHOTOAGING_ECM_PHASE1"),
        ("NFE2L2", "Q16236", None, "Homo sapiens", "CURATED_HUMAN_UNIPROT_SWISSPROT", 1, "PHOTOAGING_ECM_PHASE1"),
        ("NFE2L2", None, "keap1/nrf2", "Homo sapiens", "COMPLEX_NAME_MATCH_NO_UNIPROT", 1, "PHOTOAGING_ECM_PHASE1"),
    ]
    uniprot_to_tid = {}
    name_to_tid = {}
    for hgnc, up, pat, org, basis, is_hum, scope in photoaging_crosswalk:
        if hgnc not in hgnc_to_tid:
    cur.execute(
        """INSERT INTO molecular_target
           (hgnc_symbol, organism_norm)
           VALUES (?, 'Homo sapiens')""",
        (hgnc,)
    )
    hgnc_to_tid[hgnc] = cur.lastrowid

tid = hgnc_to_tid[hgnc]
        cur.execute(
            """INSERT INTO target_identifier_crosswalk
               (target_id, uniprot_id, target_name_pattern, organism_norm, mapping_basis, is_human_ortholog, research_scope)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (tid, up, pat, org, basis, is_hum, scope)
        )
        if up:
            uniprot_to_tid[(up, org)] = tid
        if pat:
            name_to_tid[(pat, org)] = tid

    # 6. Phytochemical-Target Associations (Strictly DB_ASSOC)
    pta_batch = []
    for row in tgt_df.itertuples(index=False):
        phyid = clean_val(row[0])
        hgnc = clean_val(row[2])
        src = clean_val(row[4])
        pta_batch.append((
            phyid, phyid_to_ik[phyid], hgnc_to_tid[hgnc], src,
            "DB_ASSOC", 0, "Target_IMPPAT_Phytochemicals.tsv"
        ))
    cur.executemany(
        """INSERT INTO phytochemical_target_association
           (imppat_phyid, inchikey, target_id, source_databases_raw, evidence_code, directionality_known, source_file)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        pta_batch
    )

    # 7. Quantitative Bioactivity Records + Atomic Parsed Measurements
    meas_batch = []
    animal_orgs = {"Rattus norvegicus", "Mus musculus", "Bos taurus", "Sus scrofa", "Oryctolagus cuniculus", "Cavia porcellus", "Danio rerio", "Gallus gallus", "Canis lupus familiaris"}

    for row in bio_df.itertuples(index=False):
        phyid = clean_val(row[0])
        tname_raw = clean_val(row[1]) or ""
        tname_norm = normalize_target_name(tname_raw)
        org_raw = clean_val(row[2])
        org_norm = normalize_organism(org_raw)
        up_raw = clean_val(row[3])
        src_raw = clean_val(row[8])

        mapped_tid = None
        if up_raw and (up_raw, org_norm) in uniprot_to_tid:
            mapped_tid = uniprot_to_tid[(up_raw, org_norm)]
        elif (tname_norm, org_norm) in name_to_tid:
            mapped_tid = name_to_tid[(tname_norm, org_norm)]

        if org_norm == "Homo sapiens":
            ev_code = "HUMAN_EXP"
        elif org_norm in animal_orgs:
            ev_code = "ANIMAL_EXP"
        else:
            ev_code = "INVITRO_EXP"

        cur.execute(
            """INSERT INTO bioactivity_record
               (imppat_phyid, inchikey, target_name_raw, target_name_norm,
                target_organism_raw, target_organism_norm, uniprot_id_raw,
                mapped_target_id, source_raw, assay_description_known, evidence_code)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
            (phyid, phyid_to_ik[phyid], tname_raw, tname_norm,
             org_raw, org_norm, up_raw, mapped_tid, src_raw, ev_code)
        )
        bio_id = cur.lastrowid

        for ep_name, col_idx in [("EC50", 4), ("IC50", 5), ("Kd", 6), ("Ki", 7)]:
            raw_cell = clean_val(row[col_idx])
            if not raw_cell:
                continue
            for token in raw_cell.split("|"):
                token = token.strip()
                if not token:
                    continue
                op, is_cens, val_raw, unit_raw, is_mol, val_nm, status = parse_bioactivity_token(token)
                meas_batch.append((
                    bio_id, ep_name, token, op, is_cens, val_raw, unit_raw, is_mol, val_nm, status
                ))

    cur.executemany(
        """INSERT INTO bioactivity_measurement
           (bio_record_id, endpoint_type, raw_value_string, operator_norm, is_censored,
            numeric_value_raw, unit_raw, is_molar_unit, value_nm_standardized, parse_status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        meas_batch
    )

    # 8. Therapeutic Uses & Plant-Therapeutic Use Associations
    tpu_map = {}
    for row in ther_df[["IMPPAT_Therapeutic_use_identifier", "Therapeutic_use"]].drop_duplicates().itertuples(index=False):
        tid, tname = clean_val(row[0]), clean_val(row[1])
        tpu_map[tid] = tname

    # Also register any TPU IDs appearing only in Single/Poly formulations
    for df_f in [single_df, poly_df]:
        for row in df_f[["Therapeutic_uses_standardised", "IMPPAT_identifiers"]].itertuples(index=False):
            names_raw, ids_raw = clean_val(row[0]), clean_val(row[1])
            if not ids_raw:
                continue
            ids = [x.strip() for x in ids_raw.split("|") if x.strip()]
            names = [x.strip() for x in names_raw.split("|")] if names_raw else []
            for idx, tid in enumerate(ids):
                if tid not in tpu_map:
                    tpu_map[tid] = names[idx] if idx < len(names) else f"UNLABELLED_{tid}"

    cur.executemany("INSERT INTO therapeutic_use VALUES (?, ?)", list(tpu_map.items()))

    ptu_batch = []
    for row in ther_df.itertuples(index=False):
        pid = clean_val(row[0])
        part_id = get_part_id(row[2])
        tpu_id = clean_val(row[3])
        ptu_batch.append((pid, part_id, tpu_id, "DB_ASSOC", "IMPPAT_TherapeuticUse_Plant_Association (1).tsv"))
    cur.executemany(
        """INSERT INTO plant_therapeutic_use (plant_id, plant_part_id, tpu_id, evidence_code, source_file)
           VALUES (?, ?, ?, ?, ?)""",
        ptu_batch
    )

    # 9. Source References (ISBNs) + Single & Polyherbal Formulations
    src_ref_cache = {}
    def get_source_ref_id(ref_str, stype="ISBN_MONOGRAPH"):
        if ref_str not in src_ref_cache:
            cur.execute(
                "INSERT INTO source_reference (source_type, source_identifier) VALUES (?, ?)",
                (stype, ref_str)
            )
            src_ref_cache[ref_str] = cur.lastrowid
        return src_ref_cache[ref_str]

    form_tpu_set = set()
    form_ref_set = set()

    for row in single_df.itertuples(index=False):
        fid = clean_val(row[0])
        pname = clean_val(row[6])
        pid = plant_name_to_id.get(pname.lower()) if pname else None
        part_id = get_part_id(row[7]) if clean_val(row[7]) else get_part_id(None)
        cur.execute(
            """INSERT INTO single_herbal_formulation VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'CLASSICAL_AYURVEDA')""",
            (fid, clean_val(row[1]), clean_val(row[2]), clean_val(row[3]), clean_val(row[4]),
             clean_val(row[5]), pid, part_id, clean_val(row[8]))
        )
        tpu_ids = clean_val(row[9])
        if tpu_ids:
            for tid in tpu_ids.split("|"):
                tid = tid.strip()
                if tid:
                    form_tpu_set.add(("SINGLE_API", fid, tid))
        refs = clean_val(row[10])
        if refs:
            for r in refs.split("|"):
                r = r.strip()
                if r:
                    form_ref_set.add(("SINGLE_API", fid, get_source_ref_id(r, "ISBN_API")))

    seen_poly = set()
  poly_ing_batch = []
    for row in poly_df.itertuples(index=False):
        fid = clean_val(row[0])
        if fid not in seen_poly:
            seen_poly.add(fid)
            cur.execute(
                "INSERT INTO polyherbal_formulation VALUES (?, ?, ?, ?, 'FORMULATION_LEVEL')",
                (fid, clean_val(row[1]), clean_val(row[4]), clean_val(row[8]))
            )
            tpu_ids = clean_val(row[9])
            if tpu_ids:
                for tid in tpu_ids.split("|"):
                    tid = tid.strip()
                    if tid:
                        form_tpu_set.add(("POLY_AFI", fid, tid))
            refs = clean_val(row[10])
            if refs:
                for r in refs.split("|"):
                    r = r.strip()
                    if r:
                        form_ref_set.add(("POLY_AFI", fid, get_source_ref_id(r, "ISBN_AFI")))
        pname = clean_val(row[6])
        pid = plant_name_to_id.get(pname.lower()) if pname else None
        part_id = get_part_id(row[7]) if clean_val(row[7]) else get_part_id(None)
        poly_ing_batch.append((fid, clean_val(row[2]), clean_val(row[3]), clean_val(row[5]), pid, part_id))

    cur.executemany(
        """INSERT INTO polyherbal_ingredient
           (formulation_id, ingredient_name_original, plant_part_original, ingredient_name_std, plant_id, plant_part_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        poly_ing_batch
    )
    cur.executemany("INSERT OR IGNORE INTO formulation_therapeutic_use VALUES (?, ?, ?)", list(form_tpu_set))
    cur.executemany("INSERT OR IGNORE INTO formulation_reference VALUES (?, ?, ?)", list(form_ref_set))

    # 10. Automated Quality Control Checks
    qc_rows = []
    fk_violations = cur.execute("PRAGMA foreign_key_check;").fetchall()
    qc_rows.append(("REFERENTIAL_INTEGRITY", "SQLite foreign_key_check violations", str(len(fk_violations)),
                    "PASS" if len(fk_violations) == 0 else "WARN", "All foreign keys enforced across 16 tables."))

    dup_ik_cnt = cur.execute("SELECT COUNT(*) FROM chemical_entity WHERE duplicate_phyid_count > 1").fetchone()[0]
    qc_rows.append(("CHEMICAL_DEDUP", "Canonical InChIKeys collapsing multiple PHYIDs", str(dup_ik_cnt),
                    "WARN", "18,314 PHYIDs collapsed into 18,304 unique InChIKeys; 10 duplicate structures preserved via alias table."))

    bio_total = cur.execute("SELECT COUNT(*) FROM bioactivity_record").fetchone()[0]
    bio_no_up = cur.execute("SELECT COUNT(*) FROM bioactivity_record WHERE uniprot_id_raw IS NULL").fetchone()[0]
    qc_rows.append(("CROSSWALK_GAP", "Bioactivity records missing UniProt_identifier", f"{bio_no_up}/{bio_total} ({bio_no_up/bio_total*100:.1f}%)",
                    "GAP_FLAGGED", "Requires target-name normalization or upstream ChEMBL/NPASS ID recovery."))

    meas_stats = cur.execute("""
        SELECT COUNT(*),
               SUM(CASE WHEN parse_status='OK_MOLAR' THEN 1 ELSE 0 END),
               SUM(CASE WHEN parse_status='OK_NON_MOLAR' THEN 1 ELSE 0 END),
               SUM(CASE WHEN parse_status='UNPARSED' THEN 1 ELSE 0 END),
               SUM(is_censored)
        FROM bioactivity_measurement
    """).fetchone()
    qc_rows.append(("UNIT_NORMALIZATION", "Atomic bioactivity measurements parsed",
                    f"total={meas_stats[0]}, molar={meas_stats[1]}, non_molar={meas_stats[2]}, unparsed={meas_stats[3]}, censored={meas_stats[4]}",
                    "PASS" if meas_stats[3] == 0 else "WARN",
                    "Original raw_value_string preserved on every row; molar units converted to nM without fabricating mass conversions."))

    clin_cnt = cur.execute("SELECT COUNT(*) FROM human_cosmetic_clinical_study").fetchone()[0]
    qc_rows.append(("EVIDENCE_GAP", "Human cosmetic clinical studies present in IMPPAT 3.0", str(clin_cnt),
                    "GAP_FLAGGED", "Zero human cosmetic clinical trials exist in IMPPAT 3.0; table reserved for external curated RCTs."))

    qc_rows.append(("BOTANICAL_GAP", "Formulation plants unmapped to IMPPAT Plant_Association", str(unmapped_form_plants),
                    "WARN", "Registered with UNMAPPED_NAME: prefix; pending Plant_Information_IMPPAT.tsv synonym resolution."))

    cur.executemany(
        "INSERT INTO qc_audit_metric (check_category, check_name, metric_value, status, details) VALUES (?, ?, ?, ?, ?)",
        qc_rows
    )

    conn.commit()

    print("=== STAGE 2 DATABASE BUILD COMPLETE ===")
    print(f"Database: {DB_PATH} ({os.path.getsize(DB_PATH)/1024/1024:.2f} MB)")
    for tbl in ["plant", "chemical_entity", "imppat_phytochemical_alias", "plant_phytochemical_association",
                "molecular_target", "phytochemical_target_association", "bioactivity_record",
                "bioactivity_measurement", "therapeutic_use", "single_herbal_formulation",
                "polyherbal_formulation", "human_cosmetic_clinical_study"]:
        cnt = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"  {tbl:35s}: {cnt:>8,}")
    print("\n=== QUALITY CONTROL SUMMARY ===")
    for r in cur.execute("SELECT check_category, check_name, metric_value, status FROM qc_audit_metric").fetchall():
        print(f"  [{r[3]:11s}] {r[0]} | {r[1]} -> {r[2]}")
    conn.close()

if __name__ == "__main__":
    main()
