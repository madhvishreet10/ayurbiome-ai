"""Verify every indexed row against the imported text and its edition digest."""
from collections import Counter
from pathlib import Path
import json
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"source/backend"))
from open_library import digest, fold, search

folder = Path(sys.argv[1])
index = folder / "open.sqlite"
inventory = json.loads((folder/"inventory.json").read_text())
db = sqlite3.connect(index.resolve().as_uri()+"?mode=ro", uri=True)
assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
assert db.execute("PRAGMA foreign_key_check").fetchone() is None
assert db.execute("SELECT count(*) FROM editions").fetchone()[0] == len(inventory)
counts = Counter()
for doc in inventory:
    rows = db.execute("""SELECT p.original,w.normalized FROM paragraphs p
        LEFT JOIN words w ON w.rowid=p.id WHERE p.edition=? ORDER BY p.id""",(doc["id"],)).fetchall()
    assert len(rows) == doc["passages"] > 0
    assert all(fold(text)==normalized for text,normalized in rows), doc["id"]
    assert digest("\n".join(text for text,_ in rows).encode()) == doc["content"], doc["id"]
    counts[doc["kind"]] += len(rows)
assert sum(counts.values()) == db.execute("SELECT count(*) FROM words").fetchone()[0]
assert search(index,"Ah.1.1.011a")[0]["source_identifier"] == "Ah.1.1.011a"
assert search(index,"हृदय की संरचना")
assert search(index,"PMC5433711")[0]["document_id"] == "PMC5433711"
print(len(inventory),"verified documents",sum(counts.values()),"verified passages",counts)
