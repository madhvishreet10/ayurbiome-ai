# Institutional acquisition

The local snapshot is separate from the web application. No production
connection, external storage writes or paid model calls are used. The input
manifest is the owner-only SHA-256 inventory from the first expansion.
The earlier 116-document collection was not supplied. Do not add its count
to either snapshot or merge without checking its inventory.

## Source checks

- Europe PMC's official EBI service returned bibliographic records and
  full-text JATS XML. Queries covered Ayurveda, Prakriti, Panchakarma,
  Rasayana and reviews of selected medicinal plants. Additional searches
  covered classical scholarship, education and pharmacopoeia research.
  These are topic searches, not a systematic review. Botanical reviews
  are counted once within the research papers. The results include case
  reports. Indexing does not establish efficacy or validate clinical advice.
- The importer requires a CC BY metadata flag and a corresponding licence
  in the article's own permissions section. It checks DOI, PMCID, article
  type, retraction indicators and body length. Mismatches, missing XML,
  restricted licences and insufficient evidence stay out of full-text search.
  Attribution and licence URLs remain linked to the preserved XML. Check
  publisher corrections and third-party exclusions before reuse.
- Shodhganga returned individual PhD metadata. Its default CC BY-NC terms
  and individual university or author rights need review. No thesis binaries
  were collected. No MD/MS coverage is inferred from PhD records.
- WHO IRIS supplied publication metadata, including the Ayurveda training,
  practice and terminology references. Noncommercial IGO terms or missing
  grants require review. OpenStax returned current licence information.
  New noncommercial editions remain metadata only. The earlier edition of
  Anatomy and Physiology was left as a lead because the second edition is
  already indexed. Previously licensed editions retain their own provenance.
- Direct NCBI Bookshelf requests returned a CAPTCHA despite HTTP 200. CCRAS
  returned 403, NCISM 406, and PCIM&H and NIIMH 503. The direct WHO and
  Europe PMC web frontends returned 403. The IRIS and EBI APIs worked.
  The requested NIIMH e-Nighantu host niimh.res.in and pmc.ncbi.nlm.nih.gov
  were absent from the active allowlist. No access controls were bypassed.

## Local workflow

Use Python 3.12 with SQLite FTS5. Run from the repository root in a private
workspace. Each build requires a new output directory. Search results change
over time. Preserve the original asset files and manifest for reproduction.

```sh
umask 077
B=source/backend
S=/workspace/fresh-institutional-stage
O=/workspace/library-files/ayurbiome-expansion
N=/workspace/library-files/fresh-institutional-index
M=/workspace/private-backups/ayurbiome-expanded.tar.sha256.json
mkdir -m 700 "$S"
python3 "$B/institutional_metadata.py" "$S/meta"
python3 "$B/institutional_sources.py" "$S/epmc"
python3 "$B/expand_private.py" "$O" "$M" "$S" "$N"
python3 "$B/audit_expansion.py" "$O" "$N"
python3 "$B/search_private.py" "$N" 'Ayurvedic Pharmacopoeia'
python3 "$B/verify_library.py" "$N" /workspace/private-backups/fresh-index.tar.gz
```

The merged permissions.json lists titles, source links and follow-up
requirements separately from the full-text assets. Metadata duplicates are
suppressed by URL, title and DOI. The full-text importer checks SHA-256,
title and DOI. Generated body paragraph numbers are extraction locators,
not page or canonical verse numbers. The backup is a private local restore
point on the same computer, not offsite storage.

## Verified results from this run

The new private directory is `/workspace/library-files/ayurbiome-institutional`.
The prior 1,041 assets and all prior document, asset, collection, section
and passage rows were checked against the original. This run added 273
DOI-distinct articles and 18,065 body passages. The combined index contains
1,314 full-text sources, 1,273 distinct article DOIs and 313,541 passages.

| New full texts by search | Articles | Passages |
| --- | ---: | ---: |
| Ayurveda research | 151 | 9,432 |
| Ayurveda scholarship | 2 | 151 |
| Botanical review search | 120 | 8,482 |

The botanical group uses Europe PMC’s review filter. Of these, 110 also
carry a review or systematic review label in publisher XML. The remaining
10 carry the broader research-article label. Grants were CC BY 4.0 for 264,
CC BY 3.0 for eight and CC BY 2.0 for one. The audit compared every new
indexed passage, its hash and locator to the licensed source XML. Search
returned 24 new DOIs for “Ayurvedic Pharmacopoeia”, 42 for “prakriti”
and 83 for “ashwagandha”.

The separate permission register now has 662 records. New leads comprise
430 articles, 105 WHO records, 67 PhD theses and seven OpenStax records.
No new complete classical work, BAMS textbook, government volume, thesis
or modern textbook was added. Some article requests failed or timed out.
Do not treat all metadata-only records as copyright denials.

The verified local backup is
`/workspace/private-backups/ayurbiome-institutional.tar.gz`.
SHA-256 is `9b8764dbabb8e059800f9293b92629f5166a606c9183592c4a884190a5ba7227`.
The matching .tar.sha256.json manifest covers the archive and individual
files. A temporary restore passed SQLite integrity, foreign-key, asset,
metadata isolation and search checks. The input archive was untouched.
