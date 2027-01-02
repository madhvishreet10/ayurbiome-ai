# Conversational Intelligence Alpha

The isolated Render service uses stage3-scientific-integration. Start from the repository root with the backend requirements installed and run python source/backend/alpha_server.py. The Render path uses Waitress and the service port. For an existing WSGI runner use alpha_server:application from source/backend, a single process with threads and HTTPS termination. Leave production render.yaml, production databases, the Netlify site and the private relay untouched.

## Review

The home page is the conversational client. /study preserves the quiz and original study tools. The static Netlify draft builder only contains that legacy exhibit. Public mode uses five attributed SARIT glosses, an eLife microbiome note and the UniProt P03956 annotation. Ask “Compare Vata and Pitta”, inspect both originals, ask “कफ के गुण समझाओ”, then try “MMP1”. A model answer is explicitly marked GPT. Unknown questions cannot receive general model answers in unfunded study mode.

The optional AYURBIOME_RESTORED_LIBRARY must be an absolute directory containing an operator-reviewed read-only SQLite snapshot. Only PUBLIC, indexed, reuse-allowed entries with provenance qualify for web answers. Do not mount private archives on a public service or change private access flags for this demo. Scientific articles require an eligible CC BY licence and DOI. Citation checks constrain identifiers and links. They cannot establish entailment or clinical efficacy.

## Privacy and access

Chats stay in tab memory by default. Separate opt-ins save up to 15 conversations of 40 messages each and a 400-character learning preference in browser local storage. A saved preference travels with each question even when history storage is off. This is device-local and readable by other users of that browser profile. Disabling either option removes its saved data. Erase chats and preferences clears this tab too. Signing out clears these data. Use separate browser profiles for separate reviewers. The service receives the current question and at most eight recent turns. Only enabled inference forwards context, public evidence and optional preferences to OpenAI with store disabled. Provider policies still apply. Do not submit health or identifying information. Keep request bodies and credentials out of logs.

This is a single-reviewer Alpha. Render accepts only the private invitation session for chat generation. Gateway bearer headers cannot enable the public study route or chat on Render. Sessions expire after one hour and are revoked on restart. Use one process and HTTPS.

## Private activation on the isolated Render service

1. Start with ALPHA_CHAT_FUNDED unset. Confirm the deployed commit on ayurbiome-study-alpha. Its startup log should show **Alpha ledger preflight** with a verification result. The authenticated check also works if the service hostname differs.
2. On a trusted local device, generate and save a unique random 48-character ASCII code in a password manager. Run `python evaluation/invite_digest.py` in a private terminal. Paste the code at both hidden prompts. Set only the resulting ALPHA_INVITE_SHA256 digest on this Render service. Never send the code to chat or put it in a URL.
3. Open the Alpha over HTTPS, select **Sign in**, enter the original invitation and select **Signed in · Study notes → Check private ledger**. The check commits a single non-billable marker, verifies it via another connection and clears its test counter. It does not invoke a model. It must report verified before inference. If it reports permissions, use the database owner to review evaluation/alpha_ledger.sql in the separate Alpha database only. Do not grant broad admin privileges.
4. The service requires OPENAI_API_KEY and ALPHA_USAGE_DATABASE_URL. Use the dedicated login ayurbiome_alpha_user and database ayurbiome_alpha_usage. TLS is required. Omit query options or specify sslmode=require or sslmode=verify-full. Leave AI_USAGE_DATABASE_URL and AI_USAGE_SQLITE unset on Render. Never substitute production bindings.
5. Only after checking a positive remaining allowance, set AI_TOTAL_CALL_LIMIT=5, AI_DAILY_CALL_LIMIT=5, ALPHA_GPT=enabled and ALPHA_CHAT_FUNDED=yes. Sign back in after restart. Verify the live model path with one private question, such as “What quality do Vata and Pitta share?” Confirm a GPT label, both source panels and a two-cent reservation decrease. Study notes alone do not verify live GPT. Remove ALPHA_CHAT_FUNDED after evaluation and retain the ledger.

## Funding and rollback

The first evaluation allowance was fully reserved. Against the second $0.50, the local ledger already reserved $0.40 for 20 attempts including one without returned usage. Do not add the metered estimate a second time. The Render ledger starts with at most $0.10. Each new GPT-4.1 mini attempt reserves $0.02 in a committed transaction before network access, including failures. Older unclassified hosted attempts cost $0.04 against the cap. Other attempts against this authorization must not run in parallel or from another ledger. Never reset, truncate, replace or clone the ledger to resume spending.

At the evaluation rates of $0.40/$1.60 per million input/output tokens, 12,000 prompt and instruction bytes plus 1,100 output tokens estimate at most $0.00656 before protocol overhead. The reservation includes headroom. Reassess prices before a new funding cycle. A source-backed reply is held until citation checks complete. Uncited general conversation can stream in paragraphs.

For rollback, disable inference and revoke invitations by removing the bindings and restarting. Use the isolated service's previous successful deployment. Preserve the usage ledger and leave production unchanged.

## Verification

Run python -m unittest discover -s evaluation with backend dependencies. With Chromium and Playwright installed run python evaluation/chat_browser.py. This starts an isolated server with a controlled provider fixture. For the original study suite start the local server on port 3091 and run python evaluation/alpha_browser.py. TEST_PRIVATE_SNAPSHOT=1 checks that the private institutional snapshot stays hidden. TEST_ALPHA_SNAPSHOT=1 is reserved for an approved PUBLIC Agni fixture.

## Separate R2 operator relay

Prefer the existing direct SigV4 instructions in R2_SNAPSHOT.md when an operator has secure signing bindings. Otherwise run snapshot_relay:application from source/backend in a dedicated temporary single-process WSGI service with the R2 environment configured there alone. Never attach this route to the preview. Require HTTPS, restrict ingress to the sender, cap bodies at 512 MiB, allow streaming and long timeouts, disable body and authorization logging, and use private temporary storage large enough for extraction. Verify request and storage quotas first.

Set RELAY_MANIFEST_SHA256 from a trusted checksum list and RELAY_EXPIRES to a Unix timestamp within one hour. Bind a fresh random RELAY_TOKEN of at least 32 characters to the service and to the sending environment via its secure host-specific authorization binding. Set RELAY_HOST on the sender to the exact trusted hostname. Run python source/backend/snapshot_relay.py ARCHIVE MANIFEST with the private files as arguments. The sender refuses redirects. The service verifies the pinned manifest, archive, extracted inventory and R2 readback before returning 204. One success locks the process. Tear down immediately and revoke the token even on error. Restarting clears the process lock. Require an independent restore and retrieval check before relying on R2. Keep all existing backups.
