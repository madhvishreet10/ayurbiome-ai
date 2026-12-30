"""Offline benchmark checks. No model calls, no costs, no automatic clinical grading."""
import argparse
import json
from pathlib import Path

def evaluate(benchmark, responses):
    results = []
    for item in benchmark["records"]:
        response = responses.get(item["id"])
        if response is None:
            continue
        expected = {r["locator"] for r in item["references"] if r.get("locator")}
        supplied = set(response.get("source_locators", []))
        results.append({
            "id": item["id"],
            "reference_status": item["reference_status"],
            "expected_locator_hits": sorted(expected & supplied),
            "expected_locator_missing": sorted(expected - supplied),
            "additional_locators_unverified": sorted(supplied - expected),
            "answer_present": bool(response.get("answer", "").strip()),
            "human_review_required": True,
            "academic_score": None
        })
    return {"total_questions": len(benchmark["records"]), "responses_checked": len(results),
            "reference_hits": sum(bool(r["expected_locator_hits"]) for r in results),
            "results": results,
            "limitations": "Locator matching is not citation entailment, factual accuracy, or clinical safety verification."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", type=Path)
    parser.add_argument("--benchmark", type=Path, default=Path(__file__).with_name("academic_benchmark_v0.1.json"))
    args = parser.parse_args()
    print(json.dumps(evaluate(json.loads(args.benchmark.read_text(encoding="utf-8")),
                              json.loads(args.responses.read_text(encoding="utf-8"))), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
