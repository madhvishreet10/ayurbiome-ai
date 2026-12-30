"""Deterministic provenance checks, not semantic entailment or clinical validation."""
import re
import unicodedata

def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())

def validate_provenance(answer, catalog):
    if not isinstance(answer, str) or not answer.strip():
        return False
    sources = {}
    for source in catalog:
        sid = source.get("source_id")
        if not isinstance(sid, str) or not re.fullmatch(r"S[1-9][0-9]*", sid) or sid in sources:
            return False
        sources[sid] = source
    if re.search(r"[\u202a-\u202e\u2066-\u2069\u200b\ufeff]", answer):
        return False
    for line in answer.splitlines():
        ids = re.findall(r"\[(S[1-9][0-9]*)\]", line)
        if any(sid not in sources for sid in ids):
            return False
        # Require quotations to match a cited original, not merely another retrieved source.
        for match in re.finditer(r'“([^”]+)”|"([^"]+)"|«([^»]+)»|‘([^’]+)’', line):
            quote = normalize(next(x for x in match.groups() if x is not None))
            tail = line[match.end():]
            attached = re.match(r"\s*((?:\[S[1-9][0-9]*\]\s*)+)", tail)
            if not attached:
                return False
            cited = re.findall(r"\[(S[1-9][0-9]*)\]", attached.group(1))
            if not quote or not any(quote in normalize(sources[sid].get("original_passage") or "") for sid in cited):
                return False
    return True
