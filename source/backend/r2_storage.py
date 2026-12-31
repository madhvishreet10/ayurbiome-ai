"""Separate R2 storage client; existing library storage remains unchanged."""

import os
import re
from urllib.parse import urlsplit


def configuration():
    names = (
        "R2_ACCESS_KEY_ID",
        "R2_SECRET_ACCESS_KEY",
        "R2_ENDPOINT_URL",
        "R2_BUCKET",
        "R2_REGION",
    )
    values = {name: os.environ.get(name, "").strip() for name in names}
    if not all(values.values()):
        raise RuntimeError("R2 configuration incomplete")
    url = urlsplit(values["R2_ENDPOINT_URL"])
    if (
        url.scheme != "https"
        or not re.fullmatch(r"[a-f0-9]{32}\.r2\.cloudflarestorage\.com", url.netloc)
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError("Invalid R2 account endpoint")
    if values["R2_BUCKET"] != "ayurbiome-knowledge" or values["R2_REGION"] != "auto":
        raise ValueError("Unexpected R2 bucket or region")
    return values


def client():
    import boto3
    from botocore.config import Config

    cfg = configuration()
    return boto3.client(
        "s3",
        endpoint_url=cfg["R2_ENDPOINT_URL"],
        aws_access_key_id=cfg["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=cfg["R2_SECRET_ACCESS_KEY"],
        region_name=cfg["R2_REGION"],
        config=Config(
            signature_version="s3v4",
            connect_timeout=5,
            read_timeout=120,
            retries={
                "total_max_attempts": 1
            },  # Send a fixed-length signed payload, not an AWS streaming checksum trailer.
            request_checksum_calculation="when_required",
            s3={"addressing_style": "path", "payload_signing_enabled": True},
        ),
    )


def probe():
    """One bounded list request, no uploads, deletes, or object names returned."""
    try:
        cfg = configuration()
        client().list_objects_v2(Bucket=cfg["R2_BUCKET"], MaxKeys=1)
        return {"connected": True, "write_verified": False}
    except Exception:
        return {"connected": False, "write_verified": False}


if __name__ == "__main__":
    import json

    result = probe()
    print(json.dumps(result))
    raise SystemExit(0 if result["connected"] else 1)
