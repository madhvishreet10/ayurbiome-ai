"""Fetch pinned public editions and rights-checked papers into a private local index."""
import argparse
import json
import re
import sqlite3
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from open_library import SCHEMA, digest, install

PINS = json.loads(Path(__file__).with_name("catalogs").joinpath("open_editions.json").read_text())
PMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
QUERIES = {
    "core": 'TITLE_ABS:ayurveda AND OPEN_ACCESS:Y AND LICENSE:"cc by" AND FIRST_PDATE:[2018-01-01 TO 2024-12-31] NOT PUB_TYPE:"retraction of publication"',
    "ploscore": '(TITLE:ayurveda OR TITLE:ayurvedic OR TITLE:"Centella asiatica") AND JOURNAL:"PLoS One" AND LICENSE:"cc by" AND OPEN_ACCESS:Y NOT PUB_TYPE:"retracted publication"',
}
XLINK = "{http://www.w3.org/1999/xlink}href"
XMLID = "{http://www.w3.org/XML/1998/namespace}id"


def fetch(path, url, offline, sha=None):
    if path.exists():
        raw = path.read_bytes()
    else:
        if offline:
            raise FileNotFoundError(path.name)
        with urllib.request.urlopen(url, timeout=45) as response:
            raw = response.read(16_000_001)
        if len(raw) > 16_000_000 or b"<html" in raw[:500].lower():
            raise ValueError("Invalid download")
    if sha and digest(raw) != sha:
        raise ValueError("Publisher hash mismatch")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    return raw


def clean(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def blocks(node, allowed):
    for child in node:
        tag = child.tag.split("}")[-1]
        if set(child.get("class", "").split()) & {
                "references", "review-questions", "learning-objectives", "further-reading",
                "suggested-reading", "critical-thinking", "multiple-choice", "answer-key", "bibliography"}:
            continue
        if tag in {"exercise", "solution", "problem"}:
            continue
        if tag == "quote" and "l" in allowed:
            yield from blocks(child, allowed)
            continue
        if tag in {"fig", "figure", "table", "table-wrap", "graphic", "media", "permissions",
                   "supplementary-material", "disp-quote", "boxed-text", "quote", "caption"}:
            continue
        if tag in allowed:
            if clean(child):
                yield child
        else:
            yield from blocks(child, allowed)


def licence(links, share=False):
    values = {link.strip().replace("http://", "https://").rstrip("/") for link in links if link}
    if len(values) != 1:
        raise ValueError("Missing or conflicting licence")
    url = values.pop()
    code = "by-sa" if share else "by"
    if not re.fullmatch(r"https://creativecommons\.org/licenses/" + code + r"/[34]\.0", url):
        raise ValueError("Ineligible licence")
    return url + "/"


def sarit(name, raw, url):
    root = ET.fromstring(raw)
    rights = licence([e.get("target") for e in root.findall(".//{*}availability//*[@target]")
                      if "creativecommons.org" in e.get("target")], True)
    stmt = root.find(".//{*}titleStmt")
    title = " · ".join(clean(e) for e in stmt.findall("{*}title"))
    credit = "SARIT · " + clean(stmt) + " · Extracted, whitespace normalized. Same licence."
    body = root.find(".//{*}body")
    rows = [(e.get(XMLID) or f"generated-{i}", clean(e))
            for i, e in enumerate(blocks(body, {"l", "ab", "p", "item"}), 1)]
    if len(rows) < 100:
        raise ValueError("Incomplete TEI")
    return dict(key="sarit:"+name, title=title, kind="SARIT", source=url, origin=url,
                credit=credit, sha=digest(raw), licence=rights, rows=rows)


def textbook(folder, name, pin, offline):
    base = f"https://raw.githubusercontent.com/openstax/osbooks-{pin.get('repo', name)}/{pin['revision']}/"
    folder = folder / (name + "-2024")

    def read(path):
        file = folder / (Path(path).parent.name + ".xml")
        return fetch(file, base + path, offline, pin["files"][path])

    collection, = [p for p in pin["files"] if p.endswith(".collection.xml")]
    raw = read(collection)
    root = ET.fromstring(raw)
    rights = licence([e.get("url") for e in root.findall("./{*}metadata/{*}license")])
    title = clean(root.find("./{*}metadata/{*}title"))
    authors = root.get("authors") or pin.get("authors") or "J. Gordon Betts et al."
    rows, hashes = [], [digest(raw)]
    for module in root.findall(".//{*}module"):
        mid = module.get("document")
        data = read(f"modules/{mid}/index.cnxml")
        hashes.append(digest(data))
        doc = ET.fromstring(data)
        if clean(doc.find("./{*}metadata/{*}content-id")) != mid:
            raise ValueError("Module identity mismatch")
        for lic in doc.findall("./{*}metadata/{*}license"):
            licence([rights, lic.get("url")])
        if doc.get("class") == "preface":
            continue
        for i, el in enumerate(blocks(doc.find("{*}content"), {"para"}), 1):
            rows.append((mid + ":" + (el.get("id") or f"generated-{i}"), clean(el)))
    return dict(key="openstax:"+name, kind="OPENSTAX", title=title, licence=rights,
                source=base.replace("raw.githubusercontent.com", "github.com").replace(
                    pin["revision"], "tree/"+pin["revision"]),
                origin=base+collection, sha=digest("".join(hashes).encode()), rows=rows,
                credit=f"{authors} · OpenStax, Rice University · {title}, 2024 snapshot. Prose extracts, whitespace normalized.")

def eligible(item):
    doi = item.get("doi", "").lower()
    types = " ".join(item.get("pubTypeList", {}).get("pubType", []))
    if (item.get("license") != "cc by" or item.get("isOpenAccess") != "Y"
            or not re.fullmatch(r"PMC[1-9]\d*", item.get("pmcid", ""))
            or not re.fullmatch(r"10\.\d{4,9}/[-a-z0-9._;()/]+", doi)
            or re.search("retract|erratum|withdraw|preprint|expression of concern|correction",
                         types + " " + item.get("title", ""), re.I)):
        raise ValueError("Ineligible discovery record")
    return doi


def article(item, raw, origin, publisher=False):
    doi = eligible(item)
    pmcid = item["pmcid"]
    if len(raw) > 8_000_000 or b"<!ENTITY" in raw.upper() or b"\0" in raw:
        raise ValueError("Unsafe JATS")
    # Remove external NLM declarations without loading DTDs or internal subsets.
    data = re.sub(rb'<!DOCTYPE\s+article\s+PUBLIC\s+"-//NLM//[^"<>\[\]]+"\s+"[^"<>\[\]]+\.dtd"\s*>', b'', raw, count=1)
    if b"<!DOCTYPE" in data.upper():
        raise ValueError("Unexpected DTD")
    root = ET.fromstring(data)
    meta = root.find("front/article-meta")
    if meta is None or root.get("article-type") not in {
            "research-article", "review-article", "systematic-review", "case-report", "brief-report"}:
        raise ValueError("Excluded publication type")
    ids = meta.findall("article-id")
    dois = {clean(x).lower() for x in ids if x.get("pub-id-type") == "doi"}
    pmcs = {clean(x).removeprefix("PMC") for x in ids if x.get("pub-id-type") in {"pmc", "pmcid"}}
    if dois != {doi} or (pmcs != {pmcid[3:]} and (pmcs or not publisher)):
        raise ValueError("Article identity mismatch")
    if any("retract" in x.get("related-article-type", "") for x in meta.iter("related-article")):
        raise ValueError("Retraction notice")
    licenses = meta.findall("./permissions/license")
    if len(licenses) != 1:
        raise ValueError("Missing or conflicting terms")
    lic = licenses[0]
    statement = clean(lic.find("license-p"))
    if (not re.search(r"creative commons attribution|creativecommons.org/licenses/by/[34]\.0/|CC BY\b", statement, re.I)
            or re.search(r"non.?commercial|no.?deriv|share.?alike|BY[- ](NC|SA|ND)", statement, re.I)):
        raise ValueError("Missing or restrictive reuse statement")
    links = [lic.get(XLINK)] + [clean(e) for e in lic.findall("{*}license_ref")]
    links.extend(x.get(XLINK) for x in lic.iter() if "creativecommons.org/licenses/" in x.get(XLINK, ""))
    rights = licence(links)
    body = root.find("body")
    if body is None:
        raise ValueError("Missing body")
    numbers = {p:i for i,p in enumerate(body.iter("p"), 1)}
    rows = [(p.get("id") or f"generated-body-p-{numbers[p]}", clean(p)) for p in blocks(body, {"p"})]
    if sum(len(t) for _, t in rows) < 500:
        raise ValueError("Insufficient full text")
    title = clean(meta.find("title-group/article-title"))
    credit = item.get("authorString") or clean(meta.find("permissions/copyright-statement"))
    if not credit:
        raise ValueError("Missing attribution")
    return dict(key=pmcid, kind="JATS", title=title, sha=digest(raw), doi=doi, rows=rows,
                source="https://doi.org/"+doi, origin=origin, licence=rights,
                credit=f"{credit} ({item.get('pubYear','')}) · {doi} · {root.get('article-type')}. Unreviewed prose extracts, whitespace normalized.")


def paper(folder, batch, item, offline):
    doi = eligible(item)
    pmc = item["pmcid"]
    if batch == "ploscore":
        if not re.fullmatch(r"10\.1371/journal\.pone\.\d+", doi):
            raise ValueError("Unexpected PLOS DOI")
        origin = f"https://journals.plos.org/plosone/article/file?id={doi}&type=manuscript"
        path = folder / (doi.split("/")[1]+".xml")
    else:
        origin = f"https://pmc-oa-opendata.s3.amazonaws.com/{pmc}.1/{pmc}.1.xml"
        path = folder / "pmc" / (pmc+".xml")
    return article(item, fetch(path, origin, offline), origin, batch == "ploscore")


def run(folder, offline):
    folder.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(folder / "open.sqlite")
    db.executescript(SCHEMA)
    log = []

    def record(name, load):
        try:
            doc = load()
            count = install(db, **doc)
            log.append(dict(id=doc["key"], status="imported" if count else "duplicate", added=count))
        except (ValueError, OSError, ET.ParseError, sqlite3.IntegrityError, KeyError) as exc:
            log.append(dict(id=name, status="excluded", reason=str(exc)[:120]))

    for name, pin in PINS.items():
        if name == "sarit":
            for file, sha in pin["files"].items():
                url = f"https://raw.githubusercontent.com/sarit/SARIT-corpus/{pin['revision']}/{file}"
                record(file, lambda: sarit(file, fetch(folder/file, url, offline, sha), url))
        else:
            record(name, lambda: textbook(folder, name, pin, offline))

    for batch, query in QUERIES.items():
        url = PMC + "search?" + urllib.parse.urlencode(dict(query=query, format="json",
                 resultType="core", pageSize=100 if batch == "core" else 30))
        try:
            items = json.loads(fetch(folder/(batch+".json"), url, offline))["resultList"]["result"]
        except (ValueError, OSError, KeyError) as exc:
            log.append(dict(id=batch, status="excluded", reason=str(exc)[:120]))
            continue
        for item in items:
            record(item.get("pmcid", item["id"]), lambda: paper(folder, batch, item, offline))

    counts = db.execute("""SELECT kind,count(distinct edition),count(*) FROM paragraphs
                            JOIN editions ON edition=editions.id GROUP BY kind""").fetchall()
    total = db.execute("SELECT count(*) FROM words").fetchone()[0]
    if total != sum(c for _, _, c in counts):
        raise RuntimeError("Index count mismatch")
    db.row_factory = sqlite3.Row
    inventory = [dict(row) for row in db.execute("""
        SELECT e.id,kind,title,doi,source,acquired_from,licence,credit,sha256,content,count(*) AS passages
        FROM editions e JOIN paragraphs p ON p.edition=e.id GROUP BY e.id ORDER BY e.id""")]
    (folder/"inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2)+"\n")
    db.close()
    print(json.dumps(dict(totals=counts, indexed=total, events=log), indent=2))
    if any(x["status"] == "excluded" and x["id"] in (*QUERIES, *PINS, *PINS["sarit"]["files"]) for x in log):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    run(args.folder, args.offline)
