#!/usr/bin/env python3
"""CI smoke test for the evidence-first AyurBiome research API."""
import os
import sqlite3
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import research_api as api

def main():
    with api.connect() as db:
        with open(os.path.join(HERE, "research_schema.sql"), encoding="utf-8") as f:
            db.executescript(f.read())
        plant = db.execute("""SELECT p.plant_id, p.scientific_name
            FROM plant p JOIN plant_phytochemical_association a ON a.plant_id=p.plant_id
            LIMIT 1""").fetchone()
        assert plant, "No plant-compound association available for graph test"
        graph = api.graph_for_plant(db, plant["plant_id"])
        assert graph["found"] and graph["nodes"][0]["type"] == "plant"
        assert any(e["relation"] == "CONTAINS/ASSOCIATED_IN_IMPPAT" for e in graph["edges"])
        search = api.search_records(db, plant["scientific_name"], 5)
        assert search["plants"], "Plant search returned no result"
        evidence = api.evidence_for(db, {"plant_id": plant["plant_id"]})
        assert evidence, "Evidence traceability endpoint returned no records"
        gaps = api.gap_report(db)
        assert "uncited_plant_compound_associations" in gaps
        assert "curated_mechanism_links" in gaps
        print("Research API smoke test passed")
        print("Graph plant:", plant["scientific_name"])
        print("Graph nodes:", len(graph["nodes"]), "edges:", len(graph["edges"]))
        print("Evidence rows:", len(evidence))
        print("Curated mechanism links:", gaps["curated_mechanism_links"])

if __name__ == "__main__":
    main()
