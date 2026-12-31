"""Stage an isolated preview and optionally deploy it as a Netlify CLI draft."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


def stage(folder, host):
    page = (Path(__file__).resolve().parents[1] / "alpha/index.html").read_text()
    if host:
        if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host):
            raise ValueError("Expected an approved HTTPS Alpha API hostname")
        page = page.replace("const backend=false", "const backend=true")
        (folder / "_redirects").write_text(
            f"/api/alpha https://{host}/api/alpha 200!\n"
        )
    (folder / "index.html").write_text(page)
    (folder / "_headers").write_text(
        "/*\n  X-Frame-Options: DENY\n  Referrer-Policy: no-referrer\n  X-Content-Type-Options: nosniff\n  X-Robots-Tag: noindex\n  Cache-Control: no-store\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-host")
    parser.add_argument("--deploy-draft", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / "site"
        folder.mkdir()
        stage(folder, args.api_host)
        print("Staged", sorted(p.name for p in folder.iterdir()), flush=True)
        if args.deploy_draft:
            if not all(
                os.environ.get(k) for k in ("NETLIFY_AUTH_TOKEN", "NETLIFY_SITE_ID")
            ):
                parser.error("Secure Netlify configuration required")
            subprocess.run(
                [
                    "netlify",
                    "deploy",
                    "--no-build",
                    "--dir",
                    "site",
                    "--site",
                    os.environ["NETLIFY_SITE_ID"],
                ],
                cwd=temp,
                check=True,
            )
