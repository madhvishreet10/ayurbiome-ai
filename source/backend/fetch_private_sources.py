"""Download only the reviewed upstream snapshots into a new, private staging area."""

import base64
import json
import os
import re
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

from select_elife import select

PINS = json.loads((Path(__file__).parent / "catalogs/private_sources.json").read_text())


def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def modules(path, repo, sha, pattern, meta):
    url = f"https://codeload.github.com/{repo}/tar.gz/{sha}"
    with (
        urllib.request.urlopen(url, timeout=240) as stream,
        tarfile.open(fileobj=stream, mode="r|gz") as tar,
        zipfile.ZipFile(path, "x", 8) as z,
    ):
        for key, value in meta.items():
            z.writestr(key, value)
        for member in tar:
            name = member.name.partition("/")[2]
            if member.isfile() and re.fullmatch(pattern, name):
                z.writestr(name, tar.extractfile(member).read())


def fetch(dest):
    os.umask(0o077)
    dest.mkdir(mode=0o700)
    for key in ["sarit", "who"]:
        (dest / (key + ".json")).write_text(json.dumps(PINS[key]))
    for record in PINS["sarit"]:
        url = (
            "https://api.github.com/repos/sarit/SARIT-corpus/git/blobs/" + record["sha"]
        )
        (dest / record["name"]).write_bytes(
            base64.b64decode(json.loads(get(url))["content"])
        )
    for key, sha in PINS["openstax"].items():
        modules(
            dest / (key + ".zip"),
            "openstax/osbooks-" + key,
            sha,
            r"collections/[^/]+\.collection\.xml|modules/[^/]+/index\.cnxml",
            {"commit": sha},
        )
    for key, source in PINS["lessons"].items():
        repo, sha = source.split("/tree/")
        license_data = json.loads(
            get(f"https://api.github.com/repos/{repo}/license?ref={sha}")
        )
        modules(
            dest / (key + ".lessons"),
            repo,
            sha,
            r"episodes/[^/]+\.[rR]?md|config.yaml",
            {"source": source, "LICENSE": base64.b64decode(license_data["content"])},
        )
    for code in ("armh", "abch", "acph", "acsj", "nmmb"):
        sha = PINS["lexicons"]
        url = f"https://raw.githubusercontent.com/sanskrit-lexicon/csl-orig/{sha}/v02/{code}/{code}"
        with zipfile.ZipFile(dest / (code + ".lex"), "x", 8) as z:
            z.writestr("commit", sha)
            z.writestr("header.xml", get(url + "header.xml"))
            z.writestr("entries.txt", get(url + ".txt"))
    commit = PINS["elife"]
    (dest / "elife.commit").write_text(commit)
    with (
        urllib.request.urlopen(
            "https://codeload.github.com/elifesciences/elife-article-xml/tar.gz/"
            + commit,
            timeout=600,
        ) as r,
        (dest / "elife.tgz").open("xb") as f,
    ):
        shutil.copyfileobj(r, f)
    select(dest)


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
