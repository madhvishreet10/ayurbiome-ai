"""Import the individually licensed SARIT Ashtanga Hridaya edition; run explicitly."""
import hashlib
import os
import urllib.request
import xml.etree.ElementTree as ET
import subprocess
import json

SOURCES = {
 "rasarnava": ("rasarnava.xml","9ff57a973bab392d2d59268638a86e06d0110367","Rasārṇava","Ray and Kaviratna 1910","4.0","Oliver Hellwig and SARIT; Digital Corpus of Sanskrit"),
 "rasayana": ("nityanatha-rasaratnakara-rasayanakhanda.xml","6a4de695e260cdf629206cbc3153d2dcb8196ef6","Rasaratnākara — Rasāyanakhaṇḍa","1939, fourth part only","4.0","SARIT and Dagmar Wujastyk 2017–2018; AyurYog; Liudmila Olalde and Dominik Wujastyk"),
 "rasaratna": ("vagbhata-rasaratnasamuccaya-comms.xml","d18fdad6cfdf54930f3a89fb4601e2bb448e04e5","Rasaratnasamuccaya with commentaries","1927 edition; mixed base and commentary","3.0","Oliver Hellwig; SARIT; Dominik Wujastyk; Aurorachana; Liudmila Olalde; AyurYog ERC grant 639363"),
 "rasahridaya": ("govindabhagavatpada-rasahrdayatantra.xml","b03dd6c2baf631a029e6495982945359da299a08","Rasahṛdayatantra with Mugdhāvabodhinī","1989 edition; mixed base and commentary","4.0","SARIT 2016–2018; Oliver Hellwig"),
 "ayurvedadipika": ("cakrapanidatta-ayurvedadipika.xml","fd1fa50b99f6baa8f7868e1f56663b2ff5c0b3ca","Charaka with Āyurvedadīpikā","1981 edition; mixed base and commentary","4.0","SARIT; anonymous transcription edited by Dominik Wujastyk"),

 "sangraha": ("astangasangraha.xml","75a5467d45efd89b4131c5f693eeccaa9f8d5208","Aṣṭāṅgasaṅgraha","Āṭhavale 1980, without Indu commentary","3.0","SARIT 2014–2018; anonymous transcription; Jinkyoung Choi and Liudmila Olalde"),
 "bhela": ("bhelasamhita.xml","8b4c99c39aabf9304023ec98937fcafb35e99169","Bhelasaṃhitā","Sastri and Sarma 1977","3.0","Tsutomu Yamashita transcription; Dominik Wujastyk TEI encoding; SARIT"),
 "chakradatta": ("cakradatta.xml","2d32b3bda84ad736d0e967d8693c353375b554f9","Cakradatta","Hariprasada Sharma 1893, without commentary","4.0","SARIT and Dagmar Wujastyk 2018; Aurorachana data entry; Liudmila Olalde TEI; AyurYog EU grant 639363")
}
NS = "{http://www.tei-c.org/ns/1.0}"
XMLID = "{http://www.w3.org/XML/1998/namespace}id"

def parse(raw,BLOB,repair_ids=False):
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()!=BLOB:
        raise ValueError("Source version changed; review before import")
    root=ET.fromstring(raw)
    body=root.find(".//"+NS+"body")
    if body is None: raise ValueError("Missing TEI body")
    rows=[]
    seen=set()
    for el in body.iter():
        if el.tag not in (NS+"p",NS+"l",NS+"ab"): continue
        loc=el.get(XMLID,"")
        if repair_ids:
            loc = (loc or "unlabelled") + "@passage-" + str(len(rows)+1)
        else:
            if not loc: loc="generated-"+str(len(rows)+1)
            if loc in seen: raise ValueError("Duplicate verse identifier")
        seen.add(loc)
        # Retain original mixed content including editorial notes and labels.
        value=" ".join("".join(el.itertext()).split())
        if value: rows.append((loc,value))
    if len(rows)<100: raise ValueError("Unexpectedly small corpus")
    return rows

def ingest(key):
    filename,BLOB,title,edition,version,CREDIT=SOURCES[key]
    URL='https://raw.githubusercontent.com/sarit/SARIT-corpus/master/'+filename
    SOURCE='https://github.com/sarit/SARIT-corpus/blob/master/'+filename
    DOC='sarit-'+key+'-'+BLOB
    CREDIT+='; extracted mixed content, whitespace normalized; CC BY-SA '+version
    import psycopg
    with urllib.request.urlopen(URL,timeout=60) as response:
        raw=response.read(30_000_001)
    if len(raw)>30_000_000: raise ValueError("Source exceeds limit")
    rows=parse(raw,BLOB,key in {"rasarnava","rasahridaya","ayurvedadipika"})
    sha=hashlib.sha256(raw).hexdigest()
    with psycopg.connect(os.environ["LIBRARY_DATABASE_URL"],connect_timeout=8) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(DOC,))
        existing=conn.execute("SELECT count(*) FROM library_passage WHERE document_id=%s",(DOC,)).fetchone()[0]
        if existing:
            if existing!=len(rows): raise ValueError("Existing import count differs")
            return {"document_id":DOC,"passages":existing,"status":"already imported"}
        conn.execute("""INSERT INTO library_document(document_id,title,document_type,language_codes,publisher,edition,source_url,licence_name,licence_url,rights_status,rights_notes,processing_status,canonical_sha256)
        VALUES (%s,%s,'CLASSICAL_TEXT','sa-Latn','SARIT',%s,%s,%s,%s,'OPEN_ACCESS_REUSE_ALLOWED',%s,'QUEUED',%s)""",(DOC,title+' — SARIT edition',edition,SOURCE,'CC BY-SA '+version,'https://creativecommons.org/licenses/by-sa/'+version+'/',CREDIT,sha))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO library_section(section_id,document_id,section_type,sequence_number,source_locator,language_code) VALUES (%s,%s,'VERSE_FRAGMENT',%s,%s,'sa-Latn')",[(DOC+":"+loc,DOC,i,loc) for i,(loc,t) in enumerate(rows,1)])
            cur.executemany("INSERT INTO library_passage(passage_id,document_id,section_id,passage_number,text_content,language_code,extraction_method,content_sha256) VALUES (%s,%s,%s,%s,%s,'sa-Latn','TEI_XML',%s)",[(DOC+":"+loc,DOC,DOC+":"+loc,i,t,hashlib.sha256(t.encode()).hexdigest()) for i,(loc,t) in enumerate(rows,1)])
        conn.execute("UPDATE library_document SET processing_status='EXTRACTED',updated_at=NOW() WHERE document_id=%s",(DOC,))
    return {"document_id":DOC,"passages":len(rows),"status":"EXTRACTED"}

if __name__=="__main__":
    import sys
    print(json.dumps(ingest(sys.argv[1]),ensure_ascii=False))
