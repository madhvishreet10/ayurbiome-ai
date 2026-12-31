# Private library expansion

This development snapshot lives outside Git. No application configuration, production
database, remote bucket, paid service or deployment was used. The original 116 files
and their identifiers were unavailable. These are isolated holdings, not confirmed
net additions. Do not sum the two counts or import into production. Compare a
read-only inventory by DOI, checksum, upstream edition and normalized title before
merging. SARIT coverage is particularly likely to overlap.

| Material | Indexed sources | Searchable passages |
|---|---:|---:|
| SARIT texts, commentaries and related yoga work | 16 | 151,494 |
| Cologne Sanskrit lexicons and supplements | 5 | 10,781 |
| OpenStax health, psychology and biology books | 9 | 48,551 |
| OpenStax Introductory Statistics 2e and ten Carpentries courses | 11 | 11,566 |
| eLife biomedical research articles | 1,000 | 73,084 |
| Total | 1,041 | 295,476 |

The SARIT count includes mixed commentaries and partial editions such as
Āyurvedasūtram chapters 1–5. The lexicons include Abhidhānaratnamālā. These
are not 21 complete Ayurveda treatises. OpenStax covers anatomy and physiology,
psychology, lifespan development, neuroscience, nutrition, nursing pharmacology,
population health and two biology books. The snapshots contain some incomplete
modules. Obvious placeholder prose was omitted. Only text was indexed. No OCR
was required. Methods include statistical analysis, research data cleaning,
organization, visualization and reproducibility. These do not fill a BAMS
curriculum or the requested clinical, botanical and pharmacological collections.

The [publisher archive](https://github.com/elifesciences/elife-article-xml)
yielded 2,098 eligible DOI records before cross-checking retraction notices.
We selected 1,000 distinct DOIs by biomedical title and abstract matches.
None matched the 14 retraction links examined in the snapshot. This is a
single-journal collection with broad biomedical relevance, not a systematic
review, an Ayurveda trials collection or proof of treatment effects. Check
current corrections and retractions before clinical use.

## Rights and access gaps

The database retains per-document source URLs, licence URLs, attribution notes,
asset checksums and passage locators. CC BY covers 1,020 sources, CC BY-SA
covers 16 and GPL v3 covers five lexicons. Preserve attribution and applicable
share-alike and source obligations. Original third-party media rights are not
cleared. Do not redistribute this snapshot without reviewing those exceptions.
OpenStax terms refer to the pinned editions, not later revisions.

The separate permissions.json contains 53 metadata-only records without assets
or passages. Each entry gives the title, source and permission issue.

- 24 NIIMH candidates need edition-specific transcription rights.
- 8 API and 4 AFI ISBN leads come from IMPPAT source citations. Verify the
  bibliographic details and obtain PCIM&H terms before copying any monograph.
- 13 WHO SMART repositories need noncommercial eligibility or separate
  permission, or clarification of guidance rights versus code licensing.
- Four additional textbooks need noncommercial, adaptation or publisher review.

The cloud proxy denied direct institutional access including Europe PMC, NCBI,
WHO, CCRAS, NIIMH, NCISM, PCIM&H, Shodhganga and OpenStax. Publisher repositories
on GitHub were available. No MD/MS or PhD thesis, government monograph or
verified BAMS textbook was acquired. Repository access alone is not reuse
permission. For theses, check both deposit terms and author rights individually.

## Use and verification

Run from the checkout with Python 3.12 and SQLite FTS5.

```sh
D=/workspace/library-files/ayurbiome-expansion
python3 source/backend/search_private.py "$D" 'skin microbiome'
python3 source/backend/search_private.py "$D" 'rūkṣo'
python3 -m unittest discover -s evaluation
```

Results include excerpt, source, licence, passage ID and locator. Generated
locators and suffixes such as @passage-N identify extraction order, not
canonical verse numbers. Confirm quotations against the preserved source. The
index is deliberately separate from the production retrieval service.

The final archive is /workspace/private-backups/ayurbiome-expanded.tar.gz with
a sibling ayurbiome-expanded.tar.sha256.json manifest. Its SHA-256 is
`2c0a367c9318557988e001e17023611c39e777554e3e79cca9a55da8670688c4`.
Both are owner-only files on the same cloud computer. This is a local restore
point, not encrypted offsite storage. The verifier unpacked a temporary copy,
compared every file, ran SQLite integrity and foreign key checks, confirmed
metadata isolation and exercised five searches and the Ah.1.1.011a locator.

To reproduce in **new** directories, allow several GB of temporary disk.
The consolidated fetcher uses the same pinned sources as the acquisition
run. It has not been rerun end to end against every upstream archive.

```sh
umask 077
python3 source/backend/fetch_private_sources.py /workspace/fresh-sources
python3 source/backend/private_index.py /workspace/fresh-sources /workspace/fresh-library
python3 source/backend/verify_library.py /workspace/fresh-library /workspace/private-backups/fresh.tar.gz
```

Keep staging and backups outside web roots and source control. A trusted
restore can be checked by extracting to an empty private directory with
Python tarfile's data filter and comparing verify_library.check(directory)
to the manifest's files map. Verify the archive digest before extraction.
