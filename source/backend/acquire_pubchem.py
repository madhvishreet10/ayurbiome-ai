"""Bounded, attributed PubChem identity lookup by exact InChIKey."""
import json
import re
import hashlib
import urllib.request
import datetime
import sqlite3
import argparse

def fetch(key, opener=urllib.request.urlopen):
    if not isinstance(key,str) or not re.fullmatch(r"[A-Z]{14}-[A-Z]{10}-[A-Z]",key):
        raise ValueError("Invalid InChIKey")
    url="https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/inchikey/"+key+"/property/InChIKey,MolecularFormula,MolecularWeight/JSON"
    with opener(urllib.request.Request(url,headers={"Accept":"application/json"}),timeout=20) as response:
        raw=response.read(1000001)
    if len(raw)>1000000:
        raise ValueError("Oversized response")
    rows=json.loads(raw)["PropertyTable"]["Properties"]
    if len(rows)!=1 or rows[0]["InChIKey"]!=key or not isinstance(rows[0]["CID"],int):
        raise ValueError("Ambiguous identity")
    return (key,rows[0]["CID"],url,datetime.datetime.now(datetime.timezone.utc).isoformat(),hashlib.sha256(raw).hexdigest(),raw.decode(),"SOURCE_RIGHTS_REVIEW_REQUIRED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output")
    p.add_argument("keys",nargs="+")
    a=p.parse_args()
    if len(a.keys)>20:
        p.error("Maximum 20 keys per run")
    import time
    with sqlite3.connect(a.output) as db:
        db.execute("CREATE TABLE IF NOT EXISTS pubchem_identity (inchikey TEXT PRIMARY KEY,cid INTEGER NOT NULL,source_url TEXT NOT NULL,fetched_at TEXT NOT NULL,sha256 TEXT NOT NULL,raw_json TEXT NOT NULL,rights_status TEXT NOT NULL)")
        for key in dict.fromkeys(a.keys):
            if db.execute("SELECT 1 FROM pubchem_identity WHERE inchikey=?",(key,)).fetchone():
                continue
            row=fetch(key)
            db.execute("INSERT INTO pubchem_identity VALUES(?,?,?,?,?,?,?)",row)
            db.commit()
            time.sleep(0.5)

if __name__=="__main__":
    main()
