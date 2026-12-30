# Block 6 • Classical retrieval and evidence review

Render runs research_api.py separately from Netlify. SQLite remains the scientific graph.
PostgreSQL holds reviewed texts. No API request creates tables, imports content, calls an
embedding provider or writes vectors. The existing requirements suffice.

## Design and risks

The former cross-table OR combined a normalized substring scan with a locator prefix,
sorted the join and fetched up to 2,500 rows. A LIMIT after sorting cannot bound that
work. The previous handler also emitted 502 on invalid citations and provider HTTP
errors. These are code-level findings. Production logs and plans have not been inspected.

* Separate indexed locator (48), concept vector (96) and lexical queries (eight facets
  of 32 each) bound rows returned. Each statement has a 2.5 second timeout. Savepoints
  preserve earlier evidence after candidate cancellation. Explicit locators bypass
  broad search. Total latency also includes connection setup and possibly Gemini.
* Sparse binary vectors encode multilingual concept membership. GIN overlap retrieves
  independent candidates, including related dimensions such as waste and urine.
  Reranking uses cosine with lower weights for related concepts, literal matches,
  verified locator boosts, uncovered facets and a repeated-edition penalty. This is
  curated vocabulary, with limited coverage of inflection, compounds and ambiguous
  stems. Candidate caps can omit relevant passages and tied selections can vary.
  Extend the vocabulary with academic review and rebuild vectors after changes.
* Only pinned SARIT importer IDs and matching URLs, licences, attribution and extracted
  TEI records qualify. The schema uses PRIVATE for all approved importer rows by
  default. RESTRICTED and unrecognized documents are excluded. Access is rechecked
  on every path including stale vectors. Keep writes to approved editions privileged.
* The latest user question can supply missing concepts. History has no evidentiary
  authority. Gemini gets the source catalog and original text. Invalid citations,
  failed quote checks and provider errors yield a 200 evidence-only response with
  a degraded reason. The checks cannot establish entailment or reliably detect all
  unsupported claims across languages. Check clinical and scientific statements,
  translations and source rights manually before release. A failed classical search
  can leave only SQLite evidence. The standalone search reports 503 on failure.

## Staging and migration

1. Back up PostgreSQL, verify restore and check free disk, connection limits and
   extension privileges on the actual Render plan. Use an isolated copy. Confirm
   PostgreSQL supports pg_trgm with
   `SELECT name, installed_version FROM pg_available_extensions WHERE name='pg_trgm';`.
   Stop if absent or creation is denied. No pgvector or paid service is required.
2. Use existing 002 knowledge tables and reviewed imports. Configure libpq through
   a secure service file and LIBRARY_DATABASE_URL through the secret manager for
   the same staging database. Never put credentials in Git. From the repository root
   during an import pause run

       export PGOPTIONS="-c lock_timeout=3s"
       psql -v ON_ERROR_STOP=1 -f source/backend/migrations/postgres/003_classical_search.sql
       psql -v ON_ERROR_STOP=1 -f source/backend/migrations/postgres/004_concept_vectors.sql
       psql -v ON_ERROR_STOP=1 -c 'VACUUM ANALYZE library_passage'
       psql -v ON_ERROR_STOP=1 -c 'VACUUM ANALYZE library_section'
       python source/backend/classical_retrieval.py
       psql -v ON_ERROR_STOP=1 -c 'VACUUM ANALYZE classical_vector'

   003 is unchanged. Its expression matches the query and its regular index builds
   block writers. For active large tables use equivalent CREATE INDEX CONCURRENTLY
   one at a time outside a transaction. Inspect pg_index.indisvalid, pg_get_indexdef
   and pg_total_relation_size before and after. IF NOT EXISTS cannot repair wrong
   or invalid indexes. 004 adds derived data only. Run indexing from a trusted worker
   with a direct connection after imports. It streams batches in one transaction.
   Measure WAL and disk headroom first. Before 004, lexical and locator search still work.
3. Run the tests below and smoke the staging URL. Check EXPLAIN (ANALYZE, BUFFERS)
   on the actual corpus for rare and common terms, inspect p95 under concurrency,
   timeouts, cold starts and 503/degraded rates. Confirm Gemini credentials and quota
   before a separately approved live /api/ask check. Verify citations and original
   passages for all evaluation variants, then ask follow-ups and comparisons.
   Do not merge until the reviewer checks Render auto-deploy settings.
4. Roll back by reverting the application commit and stopping vector refresh.
   Leave additive indexes and derived table in place. No knowledge rows or extensions
   need removal. Restrict access to derived data as for the source library.

## Reproduction

Install source/backend/requirements.txt. Set BLOCK6_TEST_DSN to a **disposable**
PostgreSQL database only. Tests create pg_trgm and a temporary isolated schema and
remove that schema on exit. The benchmark uses five supplied reference fixtures,
two synthetic passages and 10,000 synthetic distractors. It exercises 40 sequential
connections across locator, dosha, common term and comparison queries. No model cost.

    python source/backend/build_imppat_db.py
    python source/backend/smoke_test_research_api.py
    BLOCK6_NOISE=10000 python source/backend/test_block6.py
    python source/backend/smoke_block6.py "$STAGING_API_URL"

The academic benchmark has five passage-backed entries. Locator priors intentionally
use these references. Fixture checks are regression tests, not held-out accuracy.
Use evaluation/evaluate.py on reviewed responses and retain human grading for the
remaining questions. No clinical accuracy score is inferred.
