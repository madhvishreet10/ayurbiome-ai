"""Conservative evidence summaries for retrieved records; not clinical grading."""
from collections import Counter

TIERS = {
    "DB_ASSOC": ("database association", "Association does not establish direction, mechanism or efficacy."),
    "INVITRO_EXP": ("in vitro", "Laboratory results do not establish human efficacy."),
    "ANIMAL_EXP": ("animal", "Animal results may not translate to humans."),
    "HUMAN_EXP": ("human study", "Study design, intervention, outcomes and bias require review."),
    "CLASSICAL_AYURVEDA": ("classical text", "Traditional description is not modern clinical proof."),
    "FORMULATION_LEVEL": ("formulation", "Formulation evidence cannot establish individual ingredient efficacy."),
    "HUMAN_COSMETIC_CLINICAL": ("human cosmetic study", "Cosmetic outcomes cannot establish disease treatment efficacy."),
}

def summarize_evidence(records):
    """Summarize explicit evidence codes without inferring study design or effect."""
    counts = Counter()
    missing_sources = 0
    missing_citations = 0
    for record in records:
        if not (record.get("citation_known") == 1 or record.get("citation_text") or record.get("doi") or record.get("pmid")):
            missing_citations += 1
        code = record.get("evidence_code")
        counts[code if isinstance(code, str) and code in TIERS else "UNKNOWN"] += 1
        if not any(record.get(k) for k in ("source_ref_id", "source_url", "source_file", "source_name", "citation_text", "doi", "pmid")):
            missing_sources += 1
    tiers = [
        {"code": code, "count": count, "label": TIERS.get(code, ("unclassified", ""))[0],
         "limitation": TIERS.get(code, ("", "Study type and provenance require review."))[1]}
        for code, count in sorted(counts.items())
    ]
    gaps = ["Effect direction, magnitude, risk of bias and applicability require source-level assessment."]
    if not counts.get("HUMAN_EXP") and not counts.get("HUMAN_COSMETIC_CLINICAL"):
        gaps.append("No explicitly human-study-coded records in this retrieved set.")
    if missing_sources:
        gaps.append("Some records lack source identifiers.")
    if counts.get("UNKNOWN"):
        gaps.append("Some records have unclassified evidence.")
    return {"record_count": sum(counts.values()), "tiers": tiers,
            "missing_source_count": missing_sources, "missing_citation_count": missing_citations, "research_gaps": gaps,
            "clinical_efficacy_established": None, "certainty_grade": "NOT_ASSESSED",
            "scope": "retrieved_records_only"}
