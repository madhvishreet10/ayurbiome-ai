"""Bounded Europe PMC full-text acquisition; no production writes."""
import hashlib
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

MAX_BYTES = 4 * 1024 * 1024
CC_BY = re.compile(r"https?://creativecommons\.org/licenses/by/(?:3\.0|4\.0)/?")
def acquire(pmcid, fetch=None):
    if not re.fullmatch(r"PMC[1-9][0-9]*", pmcid):
        raise ValueError("Invalid PMCID")
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/" + pmcid + "/fullTextXML"
    if fetch is None:
        with urllib.request.urlopen(url, timeout=25) as response:
            raw = response.read(MAX_BYTES + 1)
    else:
        raw = fetch(url)
    if len(raw) > MAX_BYTES or b"<!ENTITY" in raw.upper() or b"<!DOCTYPE" in raw.upper():
        raise ValueError("Unsafe or oversized XML")
    root = ET.fromstring(raw)
    meta = root.find("./front/article-meta")
    if meta is None:
        raise ValueError("Missing article metadata")
    ids = [x.text for x in meta.findall("article-id") if x.get("pub-id-type") == "pmc"]
    if not any(x in (pmcid, pmcid[3:]) for x in ids):
        raise ValueError("Article identity mismatch")
    licenses = meta.findall("./permissions/license")
    links = [x.get("{http://www.w3.org/1999/xlink}href", "") for x in licenses]
    if len(links) != 1 or not CC_BY.fullmatch(links[0]):
        raise ValueError("Licence not explicitly eligible")
    body = root.find("body")
    if body is None:
        raise ValueError("No full text")
    passages = []
    for i, p in enumerate(body.iter("p"), 1):
        value = " ".join("".join(p.itertext()).split())
        if value:
            passages.append({"locator": "body-paragraph-" + str(i), "text": value})
    if not passages:
        raise ValueError("No paragraphs")
    return {"pmcid":pmcid,"source_url":url,"license_url":links[0],"sha256":hashlib.sha256(raw).hexdigest(),"title":"".join(meta.find("title-group/article-title").itertext()) if meta.find("title-group/article-title") is not None else "", "attribution_xml":ET.tostring(meta,encoding="unicode"),"passages":passages,"status":"ACQUIRED_REVIEW_REQUIRED"}

if __name__ == "__main__":
    import sys
    print(json.dumps(acquire(sys.argv[1]),ensure_ascii=False))
