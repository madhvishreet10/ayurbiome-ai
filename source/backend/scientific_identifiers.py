"""Offline identifier checks. Syntax is never proof of publication identity."""
import re

def identifier_status(doi=None, pmid=None):
    doi = str(doi or "").strip()
    pmid = str(pmid or "").strip()
    doi = re.sub(r"^(?:https://doi\.org/|doi:\s*)", "", doi, flags=re.I)
    return {
        "doi": doi or None,
        "pmid": pmid or None,
        "doi_syntax_valid": bool(re.fullmatch(r"10\.\d{4,9}/[^\s<>]+", doi, re.ASCII)),
        "pmid_syntax_valid": bool(re.fullmatch(r"[1-9][0-9]{0,8}", pmid, re.ASCII)),
        "publication_identity": "NOT_VERIFIED",
        "claim_support": "NOT_ASSESSED",
    }
