"""Import the individually licensed SARIT Ashtanga Hridaya edition; run explicitly."""
import hashlib
import os
import urllib.request
import xml.etree.ElementTree as ET
import subprocess
import json

URL = "https://raw.githubusercontent.com/sarit/SARIT-corpus/master/astangahrdayasamhita.xml"
SOURCE = "https://github.com/sarit/SARIT-corpus/blob/master/astangahrdayasamhita.xml"
BLOB = "36dd94a303b0a8c2b6d8a2f191fc012b9aebc25e"
DOC = "sarit-hridaya-"+BLOB
NS = "{http://www.tei-c.org/ns/1.0}"
XMLID = "{http://www.w3.org/XML/1998/namespace}id"
CREDIT = "SARIT 2014–2018; base text R. P. Das and R. E. Emmerick (1997); TEI conversion Richard Mahoney, Indica et Buddhica; maintenance Patrick McAllister, Dominik Wujastyk, Jinkyoung Choi. Extracted passages, whitespace normalized; CC BY-SA 3.0."

def parse(raw):
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()!=BLOB:
        raise ValueError("Source version changed; review before import")
    root=ET.fromstring(raw)
    body=root.find(".//"+NS+"body")
    if body is None: raise ValueError("Missing TEI body")
    rows=[]
    seen=set()
    for el in body.iter():
        if el.tag not in (NS+"p",NS+"l"): continue
        loc=el.get(XMLID,"")
        if not loc.startswith("Ah."): continue
        if loc in seen: raise ValueError("Duplicate verse identifier")
        seen.add(loc)
        # Retain original mixed content including editorial notes and labels.
        value=" ".join("".join(el.itertext()).split())
        if value: rows.append((loc,value))
    if len(rows)<100: raise ValueError("Unexpectedly small corpus")
    return rows

def ingest():
    import psycopg
    with urllib.request.urlopen(URL,timeout=60) as response:
        raw=response.read(30_000_001)
    if len(raw)>30_000_000: raise ValueError("Source exceeds limit")
    rows=parse(raw)
    sha=hashlib.sha256(raw).hexdigest()
    with psycopg.connect(os.environ["LIBRARY_DATABASE_URL"],connect_timeout=8) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(DOC,))
        existing=conn.execute("SELECT count(*) FROM library_passage WHERE document_id=%s",(DOC,)).fetchone()[0]
        if existing:
            if existing!=len(rows): raise ValueError("Existing import count differs")
            return {"document_id":DOC,"passages":existing,"status":"already imported"}
        conn.execute("""INSERT INTO library_document(document_id,title,document_type,language_codes,publisher,edition,source_url,licence_name,licence_url,rights_status,rights_notes,processing_status,canonical_sha256)
        VALUES (%s,'Aṣṭāṅgahṛdayasaṃhitā — SARIT edition','CLASSICAL_TEXT','sa-Latn','SARIT','Das and Emmerick 1997 digital transcription',%s,'CC BY-SA 3.0','https://creativecommons.org/licenses/by-sa/3.0/','OPEN_ACCESS_REUSE_ALLOWED',%s,'QUEUED',%s)""",(DOC,SOURCE,CREDIT,sha))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO library_section(section_id,document_id,section_type,sequence_number,source_locator,language_code) VALUES (%s,%s,'VERSE_FRAGMENT',%s,%s,'sa-Latn')",[(DOC+":"+loc,DOC,i,loc) for i,(loc,t) in enumerate(rows,1)])
            cur.executemany("INSERT INTO library_passage(passage_id,document_id,section_id,passage_number,text_content,language_code,extraction_method,content_sha256) VALUES (%s,%s,%s,%s,%s,'sa-Latn','TEI_XML',%s)",[(DOC+":"+loc,DOC,DOC+":"+loc,i,t,hashlib.sha256(t.encode()).hexdigest()) for i,(loc,t) in enumerate(rows,1)])
        conn.execute("UPDATE library_document SET processing_status='EXTRACTED',updated_at=NOW() WHERE document_id=%s",(DOC,))
    return {"document_id":DOC,"passages":len(rows),"status":"EXTRACTED"}

if __name__=="__main__":
    print(json.dumps(ingest(),ensure_ascii=False))
