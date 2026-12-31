# Private snapshot recovery

The [institutional acquisition report](INSTITUTIONAL_ACQUISITION.md) and
[aggregate inventory](evaluation/library_counts.json) describe 1,314 indexed
sources with 313,541 passages and 662 metadata-only leads. Keep the full
inventory, source files, databases, manifests and credentials outside Git
and web roots. The archive contains private information in plaintext.
Use only controlled storage and encrypted transport.

## Local recovery

Use Python 3.11 or newer and the backend requirements. Keep the manifest
digest from this trusted record separately from the backup. The manifest
authenticates the archive by its SHA-256 and identifies all expected files.
It is not a digital signature.

```sh
umask 077
pin=78af569bb9f196d8aaa21bf40c129286409b9b52fe00f87baa8e9900fcc240ef
B=/workspace/private-backups/ayurbiome-institutional
tool=source/backend/r2_snapshot.py
python "$tool" verify "$pin" --archive "$B.tar.gz" --manifest "$B.tar.sha256.json"
python "$tool" extract "$pin" --archive "$B.tar.gz" --manifest "$B.tar.sha256.json" --destination /workspace/restored-library
python evaluation/combined_retrieval.py /workspace/restored-library
```

Use a new, private destination on a trusted filesystem. Allow at least
2 GB of free scratch space. The tool validates the archive before reading
members, rejects links and unknown names, verifies individual file hashes
and tests the restored SQLite index before moving the result into place.

## Optional R2 operation

No transfer runs automatically. No changes to Render startup or production
routes are required. Operate only in an authorized private environment with
the files available. Render environment bindings do not make the Codex
filesystem available there. Confirm storage and operation quotas cover both
transfer and read-back before any live run.

Use a private bucket with public development URLs and public custom domains
disabled. Limit credentials to the bucket. Use read-only access for recovery.
Bind the existing server variable names through the environment's secret
manager. The bucket must be `ayurbiome-knowledge`. The endpoint must be
the account-specific HTTPS R2 S3 endpoint. The dedicated R2 adapter reads
`R2_BUCKET`, `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`,
`R2_SECRET_ACCESS_KEY` and `R2_REGION` (auto).
Keep all existing LIBRARY_S3_* bindings unchanged.
Do not pass credentials on the command line or enable SDK debug logging.

```sh
python "$tool" upload "$pin" --archive "$B.tar.gz" --manifest "$B.tar.sha256.json"
python "$tool" restore "$pin" --destination /workspace/restored-from-r2
python evaluation/combined_retrieval.py /workspace/restored-from-r2
```

Upload uses conditional creates under private/snapshots/<manifest digest>/.
The archive is read back and hashed before the manifest is published last.
An existing object is accepted only if its bytes match. An interrupted
upload may leave an uncommitted object. Rerun with the same trusted digest
and files to resume. No delete, public ACL, presigned URL or database
migration is performed. This is not a bucket policy check or Object Lock.

## Reconcile a prior export

No original 116-document export was present. Supply a private JSON array
with document_id and title, plus available canonical_sha256, doi, pmid,
repository_handle and source_url. Use a read-only export, never a live
production database connection.

```sh
python source/backend/library_inventory.py /workspace/restored-library /workspace/private-backups/review.json --compare /workspace/library-files/original-116.json
```

The private review file reports candidate matches against the snapshot and
earlier rows in the export. It never automatically merges or deletes anything.
Check editions, rights, alternate identifiers and near-duplicate titles before
admitting unmatched documents. The original data is excluded from all totals.

## Signing and transfer boundaries

R2 uses the dedicated R2 bindings above. The S3 SDK must read the secret
access key locally to sign each request. An HTTP secret substituted by an
outbound proxy after signing cannot provide that capability. Render and
Codex do not inherit each other's environment variables. Run only on a
trusted machine with the archive, the manifest, an approved R2 hostname
and securely injected, bucket-scoped signing credentials. Never copy a
secret into a repo, prompt, command line or diagnostic log.

The adapter signs the payload SHA-256 and uses fixed-length PUT requests.
The offline wire test stops a synthetic request before it leaves the
process. Simulated transfers and local restores do not verify live R2
access. Verify free storage and operation allowances before any live transfer.
Keep the bucket private and do not route backup files through the preview.

## Institutional end-to-end verification

Run the following from the repository with backend dependencies installed.
Use a private scratch directory with capacity for two expanded copies and a
download. Supply the manifest digest from a separately trusted record.

    python evaluation/institutional_roundtrip.py "$PRIVATE_BACKUP_DIR" "$TRUSTED_MANIFEST_SHA256"

The default is offline. It checks both checksums, restores to fresh private
storage, verifies the 1,314 / 313,541 / 662 inventory, checks every FTS5
posting against its external content and exercises combined retrieval.
The FTS5 integrity operation runs only on the isolated copy in a transaction
that rolls back. The database digest must remain unchanged.

Append --upload only with private bucket access, sufficient included quota
and working SigV4 signing. This checks authenticated prefix access, runs the
existing conditional writes with SHA-256 readback, then independently
downloads and verifies a second restoration before reporting object keys.
A failed attempt may leave an object. Retry with the same pin to verify
existing content without overwriting it.
