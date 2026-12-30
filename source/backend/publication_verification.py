"""Explicit metadata lookup; never a clinical claim verification."""
import json
from urllib.parse import urlencode
from urllib.request import urlopen
from scientific_identifiers import identifier_status

def verify_publication(doi=None, pmid=None, fetch=None):
    result = identifier_status(doi, pmid)
    if (doi and not result["doi_syntax_valid"]) or (pmid and not result["pmid_syntax_valid"]) or not (doi or pmid):
        return dict(result, publication_identity="INVALID_IDENTIFIER")
    terms = []
    if doi:
        if any(c in result["doi"] for c in '"\\'):
            return dict(result, publication_identity="INVALID_IDENTIFIER")
        terms.append('DOI:"' + result["doi"] + '"')
    if pmid:
        terms.append("EXT_ID:" + result["pmid"] + " AND SRC:MED")
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode(
        {"query":" AND ".join(terms), "format":"json", "pageSize":10, "resultType":"core"})
    try:
        if fetch is None:
            with urlopen(url, timeout=8) as response:
                raw = response.read(2000001)
                if len(raw)>2000000:
                    raise ValueError("Oversized response")
                data = json.loads(raw)
        else:
            data = fetch(url)
        matches = [r for r in data["resultList"]["result"]
                   if (not doi or str(r.get("doi","")).casefold()==result["doi"].casefold())
                   and (not pmid or (r.get("source")=="MED" and str(r.get("id"))==result["pmid"]))]
        if len(matches)!=1:
            return dict(result, publication_identity="AMBIGUOUS" if matches else "NOT_FOUND")
        record=matches[0]
        return dict(result, publication_identity="METADATA_MATCH", provider="Europe PMC",
                    title=record.get("title"), publication_year=record.get("pubYear"),
                    retraction_status="NOT_ASSESSED")
    except (OSError, ValueError, KeyError, TypeError):
        return dict(result, publication_identity="LOOKUP_UNAVAILABLE")
