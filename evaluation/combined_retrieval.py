"""Exercise actual classical and biomedical sources with the tutor, without live inference."""

import json
import sqlite3
import sys
from pathlib import Path

from conversation_cases import (
    BY_TOPIC,
    CASES,
    REFS,
    build_prompt,
    checked_answer,
    retrieval_query,
    topics,
)
from library_inventory import inventory
from search_private import search


def run(folder):
    _, counts = inventory(folder)
    if counts != json.loads(
        Path(__file__).with_name("library_counts.json").read_text()
    ):
        raise ValueError("Unexpected snapshot")
    db = sqlite3.connect(
        (folder.resolve() / "library.sqlite").as_uri() + "?mode=ro", uri=True
    )
    from alpha_server import DATA
    for locator, passage in DATA["records"]:
        hits = db.execute(
            """SELECT p.text_content FROM library_section s
               JOIN library_passage p USING(section_id)
               JOIN library_document d ON d.document_id=p.document_id
               WHERE s.source_locator=? AND d.rights_status='OPEN_ACCESS_REUSE_ALLOWED'
               AND d.licence_name='CC BY-SA 3.0'""", (locator,)
        ).fetchall()
        if hits != [(locator + " " + passage,)]:
            raise ValueError(f"Public excerpt mismatch at {locator}")
    print("Five public Sanskrit excerpts matched the indexed edition")
    tested = 0
    try:
        for case in CASES:
            for q in case["variants"].values():
                selected = topics(retrieval_query(q, []))
                if (
                    len(selected) != 1
                    or BY_TOPIC[next(iter(selected))] != case["benchmark_id"]
                ):
                    raise ValueError("Topic mismatch")
                ref = REFS[case["benchmark_id"]]
                rows = db.execute(
                    """SELECT d.title,p.text_content FROM library_document d
                    JOIN library_passage p USING(document_id)
                    JOIN library_section s ON s.section_id=p.section_id
                    WHERE source_locator=? AND d.processing_status='INDEXED'
                    AND d.rights_status='OPEN_ACCESS_REUSE_ALLOWED'""",
                    (ref["locator"],),
                ).fetchall()
                if len(rows) != 1 or ref["passage"] not in rows[0][1]:
                    raise ValueError("Missing source")
                name, passage = rows[0]
                catalog = [
                    {
                        "source_id": "S1",
                        "source_name": name,
                        "source_type": "CLASSICAL_TEXT",
                        "source_identifier": ref["locator"],
                        "original_passage": passage,
                    }
                ]
                prompt = build_prompt(q, {"source_catalog": catalog})
                answer = checked_answer("[S1]", catalog, q + " original verse")
                if (
                    passage not in prompt
                    or not answer
                    or passage not in answer
                    or checked_answer("[S99]", catalog, q)
                ):
                    raise ValueError("Citation mismatch")
                tested += 1
        history = [{"role": "user", "content": "What are Vata qualities?"}]
        if topics(retrieval_query("Compare it with Pitta", history)) != {
            "vata",
            "pitta",
        }:
            raise ValueError("Context mismatch")
        for phrase in ("skin microbiome", "Ayurvedic Pharmacopoeia", "ashwagandha"):
            hits = search(folder, phrase, 25)
            if not any(hit["doi"] and hit["source_locator"] for hit in hits):
                raise ValueError("Missing biomedical evidence")
    finally:
        db.close()
    print(
        f"{tested} multilingual citation cases, one follow-up and three biomedical searches passed"
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
