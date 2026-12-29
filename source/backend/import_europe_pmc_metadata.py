"""Explicit metadata-only import; never exposes article content to AI."""
import hashlib
import json
import os
import psycopg
from harvest_europe_pmc import discover

def ingest():
    records = discover()
    inserted = 0
    with psycopg.connect(os.environ["LIBRARY_DATABASE_URL"], connect_timeout=8) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('europe-pmc-metadata'))")
        conn.execute("""INSERT INTO library_repository(repository_id,repository_name,repository_type,base_url,protocol,terms_url)
        VALUES ('europe-pmc','Europe PMC','RESEARCH_INDEX','https://europepmc.org','REST','https://europepmc.org/Copyright') ON CONFLICT DO NOTHING""")
        for record in records:
            doi = (record.get("doi") or "").strip().lower()
            key = doi or record["source_url"]
            doc = "epmc-" + hashlib.sha256(key.encode()).hexdigest()
            year = str(record.get("year") or "")
            result = conn.execute("""INSERT INTO library_document(document_id,title,document_type,authors_json,publication_year,doi,pmid,repository_handle,source_url,source_repository_id,rights_status,rights_notes,processing_status,keywords_json)
            VALUES (%s,%s,'JOURNAL_ARTICLE',%s,%s,%s,%s,%s,%s,'europe-pmc','METADATA_ONLY','Article-level rights and study design require review','METADATA_REVIEW',%s)
            ON CONFLICT (document_id) DO NOTHING""",(doc,record["title"],json.dumps(record.get("authors")),int(year) if len(year)==4 and year.isdigit() else None,doi or None,record.get("pmid"),record.get("pmcid"),record["source_url"],json.dumps(record["topics"])))
            inserted += result.rowcount
            conn.execute("""INSERT INTO library_source_record(document_id,repository_id,external_record_id,metadata_format,raw_metadata,record_url)
            VALUES (%s,'europe-pmc',%s,'JSON',%s,%s)
            ON CONFLICT (repository_id,external_record_id) DO NOTHING""",(doc,key,json.dumps(record,ensure_ascii=False),record["source_url"]))
    return {"discovered":len(records),"inserted":inserted,"existing":len(records)-inserted,"status":"METADATA_REVIEW"}

if __name__ == "__main__":
    print(json.dumps(ingest()))
