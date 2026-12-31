"""Read-only institutional acquisition. No database credentials or paid APIs."""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

from select_elife import CC, HREF, text

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
QUERIES = {
    "Ayurveda scholarship": 'TITLE:("ayurveda education" OR "ayurvedic education" OR "BAMS students" OR "charaka samhita" OR sushruta OR "ayurvedic pharmacopoeia")',
    "Ayurveda research": "TITLE:(ayurveda OR ayurvedic OR panchakarma OR prakriti OR rasayana)",
    "Botanical reviews": 'TITLE:(ashwagandha OR "Withania somnifera" OR "Centella asiatica" OR "Tinospora cordifolia" OR "Azadirachta indica" OR "Bacopa monnieri" OR "Curcuma longa" OR triphala) AND PUB_TYPE:"review"',
}


def get(url):
    with urllib.request.urlopen(url, timeout=42) as r:
        return r.read()


def inspect_article(raw, record):
    root = ET.fromstring(raw)
    meta = root.find("front/article-meta")
    if meta is None or root.get("article-type") not in (
        "research-article",
        "review-article",
        "case-report",
        "systematic-review",
    ):
        return None
    if meta.findtext("article-id[@pub-id-type='pmcid']") != record["pmcid"]:
        return None
    doi = meta.findtext("article-id[@pub-id-type='doi']", "").strip().lower()
    if not doi or doi != record["doi"].lower() or not text(root.find("body")):
        return None
    if any(
        "retract" in a.get("related-article-type", "")
        for a in meta.iter("related-article")
    ):
        return None
    links = {
        e.get(HREF)
        for e in meta.findall("permissions/license")
        + meta.findall("permissions/license//*")
        if "creativecommons.org/licenses/" in e.get(HREF, "")
    }
    licences = meta.findall("permissions/license")
    if len(licences) != 1:
        return None
    notice = " ".join(licences[0].itertext())
    links.update(
        re.findall(
            r"https?://creativecommons.org/licenses/[a-z-]+/[0-9]+[.][0-9]+/?", notice
        )
    )
    if (
        not links
        and re.search(r"\bCC[- ]BY 4[.]0\b", notice, re.IGNORECASE)
        and "unrestricted use" in notice
    ):
        links.add("https://creativecommons.org/licenses/by/4.0/")
    links = {link.replace("http://", "https://").rstrip("/") + "/" for link in links}
    if re.search(
        r"non[- ]?commercial|no derivatives|by-nc|by-nd", notice, re.IGNORECASE
    ):
        return None
    if len(links) != 1 or not CC.fullmatch(next(iter(links))):
        return None
    rows = [
        (record["pmcid"] + "#" + (p.get("id") or f"body-p-{i}"), text(p))
        for i, p in enumerate(root.findall("body//p"), 1)
    ]
    if sum(len(p) for _, p in rows) < 1500:
        return None
    return links.pop(), rows


def fetch_full(job):
    path, row = job
    try:
        if not path.exists():
            time.sleep(0.7)
        raw = (
            path.read_bytes()
            if path.exists()
            else get(BASE + row["pmcid"] + "/fullTextXML")
        )
        if inspect_article(raw, row):
            if not path.exists():
                path.write_bytes(raw)
            return True
    except (OSError, ET.ParseError) as exc:
        print(row["pmcid"], type(exc).__name__, flush=True)
    return False


def collect(folder):
    folder.mkdir(mode=0o700, exist_ok=True)
    seen = set()
    for group, q in reversed(QUERIES.items()):
        params = {
            "query": f'({q}) AND OPEN_ACCESS:Y AND HAS_FT:Y AND NOT PUB_TYPE:"Retracted Publication"',
            "format": "json",
            "resultType": "core",
            "pageSize": 500,
        }
        result = json.loads(get(BASE + "search?" + urllib.parse.urlencode(params)))
        count = 0
        jobs = []
        for item in result["resultList"]["result"]:
            pmc = item.get("pmcid", "")
            if (
                not re.fullmatch("PMC[0-9]+", pmc)
                or not item.get("doi")
                or pmc in seen
                or item.get("isRetracted") == "Y"
            ):
                continue
            seen.add(pmc)
            row = {
                k: item.get(k)
                for k in (
                    "pmcid",
                    "doi",
                    "title",
                    "authorString",
                    "license",
                    "pmid",
                    "pubYear",
                )
            }
            row["group"] = group
            (folder / (pmc + ".json")).write_text(json.dumps(row))
            if item.get("license") != "cc by":
                continue
            jobs.append((folder / (pmc + ".xml"), row))
        with ThreadPoolExecutor(4) as pool:
            count = sum(pool.map(fetch_full, jobs))
            print(group, count, flush=True)


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
