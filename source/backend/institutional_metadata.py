"""Collect bibliographic leads only. No thesis or textbook binary requests."""

import html
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from institutional_sources import get


def meta(page, key):
    return [
        html.unescape(" ".join(x.split()))
        for x in re.findall(
            r'<meta name="' + re.escape(key) + r'" content="([^"]*)"',
            page,
            re.IGNORECASE,
        )
    ]


def thesis(folder, page=None):
    base = "https://shodhganga.inflibnet.ac.in"
    page = page or get(base + "/simple-search?query=ayurveda&rpp=100").decode()
    handles = dict.fromkeys(
        re.findall(r'headers="t2"[^>]*><a href="/handle/(10603/\d+)"', page)
    )

    def visit(handle):
        dest = folder / ("thesis-" + handle.split("/")[-1] + ".json")
        if dest.exists():
            return
        url = base + "/handle/" + handle
        time.sleep(0.6)
        try:
            doc = get(url).decode()
            title = meta(doc, "DC.title")[0]
            degree = meta(doc, "DC.type")
            if not degree:
                return
            rights = meta(doc, "DC.rights")
            record = {
                "title": title,
                "degree": degree[0],
                "url": url,
                "kind": "THESIS",
                "author": meta(doc, "DC.creator"),
                "reason": f"Shodhganga record rights {rights}. Check author/university permission and CC BY-NC terms.",
            }
            dest.write_text(json.dumps(record, ensure_ascii=False))
        except (IndexError, OSError) as e:
            print(handle, type(e).__name__)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(visit, handles))


def who(folder):
    for query in ["ayurveda", "%22medicinal%20plants%22", "%22herbal%20medicines%22"]:
        data = json.loads(
            get(
                "https://iris.who.int/server/api/discover/search/objects?query="
                + query
                + "&size=100"
            )
        )
        for row in data["_embedded"]["searchResult"]["_embedded"]["objects"]:
            x = row["_embedded"]["indexableObject"]
            if not re.search(
                "ayurved|medicinal plants|herbal medicin|traditional medicine|herbal materials|pharmacopoeia",
                x["name"],
                re.IGNORECASE,
            ):
                continue
            rights = x["metadata"].get(
                "dc.rights", [{"value": "no explicit reuse grant"}]
            )[0]["value"]
            record = {
                "title": x["name"],
                "url": "https://iris.who.int/handle/" + x["handle"],
                "kind": "MONOGRAPH",
                "reason": "WHO IRIS: "
                + rights
                + ". Verify edition and obtain permission for reuse outside terms.",
            }
            (folder / ("who-" + x["id"] + ".json")).write_text(
                json.dumps(record, ensure_ascii=False)
            )


def openstax(folder):
    data = json.loads(
        get("https://openstax.org/apps/cms/api/v2/pages/?type=books.Book&limit=200")
    )
    for item in data["items"]:
        if not re.search(
            "Nursing|Anatomy|Physiology|Pharmacology|Microbiology|Mental Health|Pathophysiology|Nutrition|Medical |Health Science",
            item["title"],
        ):
            continue
        detail = json.loads(get(item["meta"]["detail_url"]))
        record = {
            "title": item["title"],
            "url": item["meta"]["html_url"],
            "kind": "TEXTBOOK",
            "reason": "OpenStax edition: "
            + str(detail.get("license_url"))
            + ". Check permitted uses and excluded materials.",
        }
        (folder / ("openstax-" + str(item["id"]) + ".json")).write_text(
            json.dumps(record)
        )


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True, mode=0o700)
    for source in (openstax, who, thesis):
        try:
            source(folder)
        except OSError as e:
            print(source.__name__, e)
