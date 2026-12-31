# Conversational Intelligence Alpha

The isolated Render service uses stage3-scientific-integration. Start from the repository root with the backend requirements installed and run python source/backend/alpha_server.py. The Render path uses Waitress and the service port. For an existing WSGI runner use alpha_server:application from source/backend, a single process with threads and HTTPS termination. Leave production render.yaml, production databases, the Netlify site and the private relay untouched.

## Review

The home page is the conversational client. /study preserves the quiz and original study tools. The static Netlify draft builder only contains that legacy exhibit. Public mode uses five attributed SARIT glosses, an eLife microbiome note and the UniProt P03956 annotation. Ask “Compare Vata and Pitta”, inspect both originals, ask “कफ के गुण समझाओ”, then try “MMP1”. A model answer is explicitly marked GPT. Unknown questions cannot receive general model answers in unfunded study mode.

The optional AYURBIOME_RESTORED_LIBRARY must be an absolute directory containing an operator-reviewed read-only SQLite snapshot. Only PUBLIC, indexed, reuse-allowed entries with provenance qualify for web answers. Do not mount private archives on a public service or change private access flags for this demo. Scientific articles require an eligible CC BY licence and DOI. Citation checks constrain identifiers and links. They cannot establish entailment or clinical efficacy.

## Privacy and access

Chats stay in tab memory by default. Memory opt-in saves up to 15 conversations of 40 messages each and an optional 400-character learning preference in browser local storage. This is device-local and readable by other users of that browser profile. Turning memory off removes saved data. Erase all chats clears this tab too. Signing out clears these data. Use separate browser profiles for separate reviewers. The service receives the current question and at most eight recent turns. Only enabled inference forwards context, public evidence and optional preferences to OpenAI with store disabled. Provider policies still apply. Do not submit health or identifying information. Keep request bodies and credentials out of logs.

This Alpha supports a single invited reviewer, not multi-user accounts. Bind ALPHA_INVITE_SHA256 to the lowercase SHA-256 digest of a random invitation with at least 32 bytes of entropy. Distribute the invitation privately. Do not reuse the gateway token. Secure HttpOnly SameSite cookies expire after one hour. Sessions are process-local and are revoked on restart. Use HTTPS. A trusted authenticated gateway can instead inject ALPHA_GATEWAY_TOKEN as a bearer after stripping inbound authorization. The frontend receives no service secrets.

## Funding and rollback

The previous evaluation allowance is exhausted. Leave ALPHA_CHAT_FUNDED unset. ALPHA_GPT alone cannot enable spending. A future funded session needs explicit authorization, ALPHA_CHAT_FUNDED=yes, ALPHA_GPT=enabled, OPENAI_API_KEY, positive AI_TOTAL_CALL_LIMIT and AI_DAILY_CALL_LIMIT, and an isolated persistent ledger. Limits count attempts, including failures, and do not measure currency. The global throttle allows 60 requests per minute per process. Apply ingress rate limits before broader access.

Render requires ALPHA_USAGE_DATABASE_URL for a dedicated database named ayurbiome_alpha_usage with a dedicated restricted role. The URL must omit query options. TLS is required. Never bind the production database. AI_USAGE_DATABASE_URL must be unset. Only local single-host testing may use an absolute persistent AI_USAGE_SQLITE instead of the Alpha PostgreSQL binding. Ephemeral Render SQLite is refused. Requests use GPT-4.1 mini with at most 1,100 output tokens. Draft paragraphs can be replaced by study notes if final validation fails.

For rollback, disable inference and revoke invitations by removing the bindings and restarting. Use the isolated service's previous successful deployment. Preserve the usage ledger and leave production unchanged.

## Verification

Run python -m unittest discover -s evaluation with backend dependencies. With Chromium and Playwright installed run python evaluation/chat_browser.py. This starts an isolated server with a controlled provider fixture. For the original study suite start the local server on port 3091 and run python evaluation/alpha_browser.py. TEST_PRIVATE_SNAPSHOT=1 checks that the private institutional snapshot stays hidden. TEST_ALPHA_SNAPSHOT=1 is reserved for an approved PUBLIC Agni fixture.

## Separate R2 operator relay

Prefer the existing direct SigV4 instructions in R2_SNAPSHOT.md when an operator has secure signing bindings. Otherwise run snapshot_relay:application from source/backend in a dedicated temporary single-process WSGI service with the R2 environment configured there alone. Never attach this route to the preview. Require HTTPS, restrict ingress to the sender, cap bodies at 512 MiB, allow streaming and long timeouts, disable body and authorization logging, and use private temporary storage large enough for extraction. Verify request and storage quotas first.

Set RELAY_MANIFEST_SHA256 from a trusted checksum list and RELAY_EXPIRES to a Unix timestamp within one hour. Bind a fresh random RELAY_TOKEN of at least 32 characters to the service and to the sending environment via its secure host-specific authorization binding. Set RELAY_HOST on the sender to the exact trusted hostname. Run python source/backend/snapshot_relay.py ARCHIVE MANIFEST with the private files as arguments. The sender refuses redirects. The service verifies the pinned manifest, archive, extracted inventory and R2 readback before returning 204. One success locks the process. Tear down immediately and revoke the token even on error. Restarting clears the process lock. Require an independent restore and retrieval check before relying on R2. Keep all existing backups.
