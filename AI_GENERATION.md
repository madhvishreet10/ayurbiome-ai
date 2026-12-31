# Research chat generation

The research API uses OpenAI Responses by default. Without a configured allowance, the API still returns retrieved source cards. Configuration is server-side. Never put provider keys in the browser, Git or the library backup.

## Controls

| Setting | Behavior |
| --- | --- |
| AI_PROVIDER | Defaults to openai. Explicit gemini selects Gemini alone. Other values disable generation. |
| OPENAI_MODEL | Defaults to gpt-4.1-mini. Override with an approved Responses-compatible model. |
| AI_GEMINI_FALLBACK | Off unless set to 1. A fallback sends the same bounded data to a second provider and uses another reservation. |
| AI_DAILY_CALL_LIMIT | Maximum shared attempts per UTC day. Defaults to zero. |
| AI_TOTAL_CALL_LIMIT | Maximum shared attempts over the lifetime of this ledger. Defaults to zero. |
| OPENAI_TEST_CALL_LIMIT | If retained from the test adapter, further restricts the total allowance to the lower of this value and 20. |
| AI_USAGE_DATABASE_URL | Dedicated persistent PostgreSQL connection for all workers. Requires permission to create and update the ayurbiome_ai_usage table. |
| AI_USAGE_SQLITE | Alternative absolute path on a private persistent filesystem for a single host. Use a dedicated file. |
| AYURBIOME_OPEN_INDEX | Absolute path to the verified open.sqlite read-only library. Separate from usage storage. |

Configure exactly one ledger. An ephemeral filesystem loses counters on replacement. Reusing the same persistent database preserves reservations across processes. Configure the ledger and positive limits only after spend approval. The service does not provision storage. It reads provider credentials from existing server environment variables.

A request reserves a slot before network access. Failed and timed-out attempts stay counted. A busy worker or a blocked budget cannot trigger fallback. Citation failures return evidence only. The ledger stores an opaque request ID, UTC date, provider, prompt byte count and optional provider-reported token counts. It contains no questions or answers. A missing token count can mean a failed attempt or unavailable telemetry.

Limits apply to all clients collectively. They bound attempts, not currency. Input is capped at 60,000 UTF-8 bytes per provider request and output at 2,048 tokens. Model prices vary. Public access can consume the shared allowance. Apply appropriate access controls before enabling paid traffic.

## Verification

Run the existing backend suite and tests/open_chat_smoke.py using the local open index and disposable IMPPAT database as described in evaluation/open_library/README.md. The browser test removes provider credentials and intercepts the Responses transport for the simulation. To restore the private backup, verify the ZIP against its sidecar, extract into a fresh private directory, run `sha256sum -c SHA256SUMS` there and run `python tests/verify_open_index.py /path/to/restored-directory` from the repository. Do not publish the archive or place it under public/.
