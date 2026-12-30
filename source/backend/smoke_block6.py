"""Read-only smoke checks. Pass a staging API base URL. No model calls."""

import json
import sys
from urllib.parse import urlencode
from urllib.request import urlopen


def check(base):
    def get(path):
        with urlopen(base.rstrip("/") + path, timeout=60) as response:
            return json.load(response)

    assert get("/health")["ok"]
    for query, locator in [
        ("वात के गुण", "Ah.1.1.011a"),
        ("pitta guna", "Ah.1.1.011c"),
        ("kapha qualities", "Ah.1.1.012a"),
    ]:
        row = get("/api/classical/search?" + urlencode({"q": query}))["records"][0]
        assert (
            row["source_identifier"] == locator and row["text"] and row["attribution"]
        )
        assert row["licence_url"] and row["evidence_type"] == "CLASSICAL_STATEMENT"
    print("Block 6 smoke passed")


if __name__ == "__main__":
    check(sys.argv[1])
