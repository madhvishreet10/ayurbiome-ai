"""Study-level assessment; metadata alone never qualifies as reviewed evidence."""
from collections import defaultdict

DESIGNS = {"SYSTEMATIC_REVIEW", "RCT", "NONRANDOMIZED", "OBSERVATIONAL",
           "CASE_REPORT", "ANIMAL", "IN_VITRO", "OTHER"}
DIRECTIONS = {"BENEFIT", "HARM", "NO_CLEAR_EFFECT", "UNCERTAIN"}

def assess_studies(studies):
    groups = defaultdict(list)
    excluded = []
    for study in studies:
        # Explicit curator decisions, not inferred from title or abstract.
        required = ("study_id", "source_locator", "reviewer_id", "population",
                    "intervention", "comparator", "outcome", "timepoint", "limitations")
        if (study.get("review_status") != "VERIFIED" or
            study.get("design") not in DESIGNS or
            study.get("direction") not in DIRECTIONS or
            not all(isinstance(study.get(k), str) and study[k].strip() for k in required)):
            excluded.append(study.get("study_id"))
            continue
        key = tuple(study[k].strip() for k in
                    ("population", "intervention", "comparator", "outcome", "timepoint"))
        groups[(study["design"],) + key].append(study)
    comparisons = []
    for key, records in sorted(groups.items()):
        by_id = defaultdict(set)
        for record in records:
            by_id[record["study_id"]].add(record["direction"])
        directions = set().union(*by_id.values())
        consistent = [next(iter(v)) for v in by_id.values() if len(v) == 1 and "UNCERTAIN" not in v]
        comparisons.append({
            "comparison": dict(zip(("design", "population", "intervention", "comparator", "outcome", "timepoint"), key)),
            "study_count": len(by_id),
            "directions": sorted(directions),
            "potential_disagreement": len(set(consistent)) > 1,
            "inconsistent_duplicate": any(len(v) > 1 for v in by_id.values()),
            "certainty": "NOT_ASSESSED",
        })
    return {"comparisons": comparisons, "excluded_study_ids": excluded,
            "clinical_recommendation": None,
            "limitations": "Exact comparison labels only; no pooled effect, causal inference or GRADE assessment."}
