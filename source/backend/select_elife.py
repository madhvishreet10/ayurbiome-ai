"""Select licensed biomedical articles from a pinned official eLife JATS archive."""

import json
import re
import tarfile
from pathlib import Path
from xml.etree import ElementTree as ET

TOPICS = [
    r"ayurved\w*|phytochemical\w*|medicinal plants?|natural products?|flavonoids?|polyphenols?|curcumin|terpenoids?",
    r"skin|dermat\w+|epiderm\w*|keratinocytes?|psoriasis|wound healing|melano[cm]\w+|hair follicles?",
    r"gut microbi\w+|microbiome|microbiota|gut health|dietary|nutrition\w*|pharmacolog\w*|analges\w+",
    r"inflammation|inflammatory|oxidative stress|obesity|diabetes|metabolic syndrome|chronic pain|arthritis",
]
TERMS = [re.compile(r"\b(?:" + term + r")\b", re.IGNORECASE) for term in TOPICS]
CC = re.compile(r"https?://creativecommons.org/licenses/by/[234]\.0/?")
HREF = "{http://www.w3.org/1999/xlink}href"


def text(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def select(folder):
    commit = (folder / "elife.commit").read_text().strip()
    dest = folder / "papers"
    dest.mkdir(exist_ok=True)
    best = {}
    retracted = set()
    with tarfile.open(folder / "elife.tgz", "r|gz") as archive:
        for member in archive:
            match = re.fullmatch(
                r"elife-article-xml-"
                + re.escape(commit)
                + r"/articles/elife-(\d+)-v(\d+)\.xml",
                member.name,
            )
            if not match or not member.isfile():
                continue
            data = archive.extractfile(member).read()
            if b'article-type="retraction"' in data[:1300]:
                for link in ET.fromstring(data).findall(".//related-article"):
                    retracted.add(link.get(HREF, "").lower())
                continue
            if b'article-type="research-article"' not in data[:1200]:
                continue
            header = data.partition(b"</front>")[0]
            if not any(
                term.search(header.decode("utf-8", "replace")) for term in TERMS
            ):
                continue
            root = ET.fromstring(data)
            meta = root.find("front/article-meta")
            title = text(meta.find("title-group/article-title"))
            abstract = text(meta.find("abstract"))
            doi = meta.findtext("article-id[@pub-id-type='doi']")
            license = meta.find("permissions/license")
            if not doi or license is None or not CC.fullmatch(license.get(HREF, "")):
                continue
            if (
                len(text(root.find("body"))) < 2000
                or meta.find(
                    "related-article[@related-article-type='retracted-article']"
                )
                is not None
            ):
                continue
            score = sum(
                (8 - i) * (4 * bool(t.search(title)) + bool(t.search(abstract)))
                for i, t in enumerate(TERMS)
            )
            if not score or (doi in best and best[doi][1] >= int(match[2])):
                continue
            path = dest / Path(member.name).name
            path.write_bytes(data)
            best[doi] = (score, int(match[2]), path.name, title)
    ranked = sorted(
        (v for k, v in best.items() if k.lower() not in retracted), reverse=True
    )
    (folder / "papers.json").write_text(json.dumps(ranked, ensure_ascii=False))
    print(len(ranked), "eligible eLife articles")


if __name__ == "__main__":
    select(Path.cwd())
