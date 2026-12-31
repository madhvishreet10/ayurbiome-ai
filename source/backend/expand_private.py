"""Extend a verified library snapshot in a new local directory only."""

import html
import json
import os
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from institutional_sources import inspect_article, text
from private_index import SHA, Library, save_permissions
from verify_library import check


def plain(title):
    return " ".join(re.sub("<[^>]+>", "", html.unescape(title)).split())


def add_lead(db, record, pending):
    title = plain(record["title"])
    url = record["url"]
    reason = record["reason"]
    if db.execute(
        "SELECT 1 FROM library_document WHERE source_url=? OR lower(title)=lower(?) OR lower(doi)=lower(?)",
        (url, title, record.get("doi")),
    ).fetchone():
        return
    db.execute(
        """INSERT INTO library_document
        (document_id,title,source_url,document_type,degree,authors_json,doi,pmid,
        rights_status,processing_status,rights_notes)
        VALUES(?,?,?,?,?,?,?,?,'METADATA_ONLY','METADATA_REVIEW',?)""",
        (
            SHA(url.encode()),
            title,
            url,
            record["kind"],
            record.get("degree"),
            json.dumps(record.get("author", [])),
            record.get("doi"),
            record.get("pmid"),
            reason,
        ),
    )
    pending.append([title, url, reason])


def add_paper(lib, path, item, pending):
    url = "https://europepmc.org/articles/" + item["pmcid"]
    raw = path.read_bytes() if path.exists() and item["license"] == "cc by" else None
    parsed = inspect_article(raw, item) if raw else None
    if not parsed:
        grant = item.get("license") or "unspecified"
        reason = f"Europe PMC metadata reports {grant}. Verify publisher terms and permissions before ingestion."
        if grant == "cc by":
            reason = "CC BY reported. XML absent, out of scope or licence/identity not independently confirmed."
        add_lead(
            lib.db,
            dict(
                item,
                url=url,
                kind="JOURNAL_ARTICLE",
                reason=reason,
                author=[item.get("authorString")],
            ),
            pending,
        )
        return
    licence, rows = parsed
    root = ET.fromstring(raw)
    meta = root.find("front/article-meta")
    title = text(meta.find("title-group/article-title")) or plain(item["title"])
    kind = (
        "REVIEW"
        if "review" in root.get("article-type", "")
        or item["group"] == "Botanical reviews"
        else "JOURNAL_ARTICLE"
    )
    credit = " | ".join(
        filter(
            None,
            [
                item.get("authorString"),
                text(meta.find("permissions/copyright-statement")),
                item["pmcid"],
            ],
        )
    )
    if lib.add(
        title, kind, item["group"], url, licence, credit, raw, rows, item["doi"]
    ):
        lib.db.execute(
            """UPDATE library_document SET repository_handle=?,pmid=?,authors_json=?,publication_year=?
            WHERE document_id=?""",
            (
                item["pmcid"],
                item.get("pmid"),
                json.dumps([item["authorString"]]),
                item["pubYear"],
                SHA(raw),
            ),
        )


def expand(old, manifest, stage, out):
    os.umask(0o077)
    if check(old) != json.loads(manifest.read_text())["files"]:
        raise ValueError("Input snapshot differs from verified backup")
    lib = Library.copy_snapshot(old, out)
    pending = json.loads((out / "permissions.json").read_text())
    try:
        # Full texts take precedence over duplicate metadata leads.
        paths = sorted(
            (stage / "epmc").glob("PMC*.json"),
            key=lambda p: (not p.with_suffix(".xml").exists(), p.name),
        )
        for path in paths:
            add_paper(
                lib, path.with_suffix(".xml"), json.loads(path.read_text()), pending
            )
        for path in sorted((stage / "meta").glob("*.json")):
            add_lead(lib.db, json.loads(path.read_text()), pending)
        save_permissions(out, pending)
        lib.finish()
    except Exception:
        lib.db.close()
        raise


if __name__ == "__main__":
    expand(*(Path(arg).resolve() for arg in sys.argv[1:]))
