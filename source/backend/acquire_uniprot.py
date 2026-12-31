"""Build a separate, attributed protein annotation database; never modify IMPPAT."""
import argparse
import datetime
import hashlib
import json
import re
import sqlite3
import time
import urllib.request
from pathlib import Path

ACCESSION = re.compile(r"(?:[OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9](?:[A-Z][A-Z0-9]{2}[0-9]){1,2})")
LICENSE = "https://creativecommons.org/licenses/by/4.0/"

def fetch(accession, opener=urllib.request.urlopen):
    if not ACCESSION.fullmatch(accession):
        raise ValueError("Invalid accession")
    url = "https://rest.uniprot.org/uniprotkb/" + accession + ".json"
    with opener(urllib.request.Request(url, headers={"Accept":"application/json","User-Agent":"AyurBiome research enrichment"}), timeout=20) as response:
        raw = response.read(4_000_001)
        release = response.headers.get("X-UniProt-Release", "")
    if len(raw)>4_000_000:
        raise ValueError("Response too large")
    data = json.loads(raw)
    if data.get("primaryAccession") != accession:
        raise ValueError("Accession mismatch; manual review required")
    organism = data["organism"]
    if not isinstance(organism.get("taxonId"), int):
        raise ValueError("Missing taxonomy")
    return (accession, organism["taxonId"], organism["scientificName"], data["entryType"],
            release, datetime.datetime.now(datetime.timezone.utc).isoformat(),
            hashlib.sha256(raw).hexdigest(), url, LICENSE, raw.decode("utf-8"))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("imppat", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    if args.imppat.resolve()==args.output.resolve() or not 1<=args.limit<=200:
        parser.error("Use a separate output and limit 1–200")
    with sqlite3.connect(args.imppat.resolve().as_uri()+"?mode=ro",uri=True) as source:
        candidates = [r[0] for r in source.execute("SELECT DISTINCT uniprot_id FROM target_identifier_crosswalk WHERE uniprot_id IS NOT NULL UNION SELECT DISTINCT uniprot_id_raw FROM bioactivity_record WHERE uniprot_id_raw IS NOT NULL ORDER BY 1") if isinstance(r[0], str) and ACCESSION.fullmatch(r[0])]
    with sqlite3.connect(args.output) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS protein_annotation(
            accession TEXT PRIMARY KEY, taxon_id INTEGER NOT NULL, organism TEXT NOT NULL,
            entry_type TEXT NOT NULL, release TEXT NOT NULL, fetched_at TEXT NOT NULL,
            sha256 TEXT NOT NULL, source_url TEXT NOT NULL, license_url TEXT NOT NULL,
            raw_json TEXT NOT NULL)""")
        existing = {r[0] for r in db.execute("SELECT accession FROM protein_annotation")}
        imported=0
        failures=[]
        for accession in [a for a in candidates if a not in existing][:args.limit]:
            try:
                row=fetch(accession)
                db.execute("INSERT INTO protein_annotation VALUES(?,?,?,?,?,?,?,?,?,?)",row)
                db.commit()
                imported+=1
            except (OSError, ValueError, KeyError, TypeError) as exc:
                failures.append({"accession":accession,"error":type(exc).__name__})
            time.sleep(0.5)
        print(json.dumps({"candidates":len(candidates),"imported":imported,"failures":failures,
            "attribution":"UniProt Consortium, CC BY 4.0",
            "limitation":"Protein annotation is not evidence of phytochemical efficacy."}))

if __name__=="__main__":
    main()
