"""Exercise shared answer logic against the five benchmark excerpts, without a database."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "source/backend"))
from conversation import build_prompt, checked_answer, retrieval_query, topics

CASES = json.loads((HERE / "multilingual_cases.json").read_text())["cases"]
RECORDS = json.loads((HERE / "academic_benchmark_v0.1.json").read_text())["records"]
REFS = {r["id"]: r["references"][0] for r in RECORDS if r["references"]}
BY_TOPIC = dict(zip(("vata", "pitta", "kapha", "dhatu", "mala"),
                    ("AB-001", "AB-002", "AB-003", "AB-013", "AB-016")))


def exercise(generate, question, history):
    selected = topics(retrieval_query(question, history))
    catalog = []
    for topic, key in BY_TOPIC.items():
        if topic in selected:
            ref = REFS[key]
            catalog.append(dict(source_id=f"S{len(catalog)+1}", source_name=ref["edition"],
                                source_identifier=ref["locator"], original_passage=ref["passage"],
                                source_type="CLASSICAL_TEXT"))
    context = dict(source_catalog=catalog, conversation_history_unverified=history[-6:])
    raw = generate(build_prompt(question, context))
    answer = checked_answer(raw, catalog, question)
    if answer is None:
        raise ValueError(f"Rejected citation in {raw}")
    history.extend([dict(role="user", content=question), dict(role="assistant", content=answer)])
    return answer
