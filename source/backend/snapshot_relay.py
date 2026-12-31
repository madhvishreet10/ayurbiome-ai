"""Single-use operator WSGI service. Never mount in the public Alpha."""

import hmac
import os
from pathlib import Path
import re
import tempfile
import threading
import time
import urllib.request

from r2_snapshot import digest, transfer

gate = threading.Lock()
completed = False
LIMIT = 512 * 1024 * 1024


def receive(stream, path, size):
    with path.open("xb") as file:
        while size:
            chunk = stream.read(min(size, 1024 * 1024))
            if not chunk:
                raise ValueError
            file.write(chunk)
            size -= len(chunk)


def application(env, start):
    global completed

    def result(status):
        start(status, [("Cache-Control", "no-store")])
        return [b""]

    token = os.getenv("RELAY_TOKEN", "")
    pin = os.getenv("RELAY_MANIFEST_SHA256", "")
    expiry = os.getenv("RELAY_EXPIRES", "")
    if not (
        env["REQUEST_METHOD"] == "POST"
        and env["PATH_INFO"] == "/snapshot"
        and re.fullmatch("[0-9a-f]{64}", pin)
        and len(token) >= 32
        and token.isascii()
        and hmac.compare_digest(
            env.get("HTTP_AUTHORIZATION", "").encode(), ("Bearer " + token).encode()
        )
        and expiry.isdigit()
        and 0 < int(expiry) - time.time() <= 3600
    ):
        return result("403 Forbidden")
    if not gate.acquire(False):
        return result("409 Conflict")
    try:
        if completed:
            return result("409 Conflict")
        total = int(env.get("CONTENT_LENGTH", "0"))
        size = int(env.get("HTTP_X_MANIFEST_LENGTH", "0"))
        if not 0 < size <= 2**20 or not size < total <= LIMIT:
            return result("413 Payload Too Large")
        with tempfile.TemporaryDirectory() as folder:
            manifest = Path(folder) / "manifest.json"
            archive = Path(folder) / "library.tar.gz"
            receive(env["wsgi.input"], manifest, size)
            if digest(manifest) != pin:
                return result("400 Bad Request")
            receive(env["wsgi.input"], archive, total - size)
            transfer("upload", pin, archive=archive, manifest=manifest)
            completed = True
        return result("204 No Content")
    except (ValueError, TypeError):
        return result("400 Bad Request")
    except Exception:
        return result("502 Bad Gateway")
    finally:
        gate.release()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def send(archive, manifest):
    host = os.environ["RELAY_HOST"]
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host):
        raise ValueError

    def chunks():
        for path in (manifest, archive):
            with path.open("rb") as src:
                yield from iter(lambda: src.read(1024 * 1024), b"")

    size = manifest.stat().st_size
    req = urllib.request.Request(
        "https://" + host + "/snapshot",
        data=chunks(),
        headers={
            "Authorization": "Bearer " + os.environ["RELAY_TOKEN"],
            "Content-Type": "application/octet-stream",
            "Content-Length": str(size + archive.stat().st_size),
            "X-Manifest-Length": str(size),
        },
    )
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=900) as response:
        if response.status != 204:
            raise RuntimeError("Unconfirmed snapshot")


if __name__ == "__main__":
    import sys

    try:
        send(Path(sys.argv[1]), Path(sys.argv[2]))
    except Exception:
        sys.exit("Snapshot transfer failed")
