# AyurBiome Alpha release

The only public exhibit is alpha/index.html. It contains five attributed SARIT passages and glosses, an eLife study note and a protein annotation. The latter maps human MMP1 to P03956 via the IMPPAT curated human crosswalk. UniProt Consortium data are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The microbiome note summarizes [eLife 87192](https://doi.org/10.7554/eLife.87192). Neither establishes treatment efficacy. No private search, uploads or account access are exposed.

## Verify

From the repository root with backend requirements installed, run:

    python -m unittest discover -s evaluation
    python source/backend/alpha_server.py

Run python evaluation/alpha_browser.py in another shell with Chromium and Playwright. The loopback server on port 3091 is for testing. The public page keeps topic and quiz state in the current tab. Reset clears them. Simple memory cues and quizzes use local rules. Comparisons use local rules unless authenticated generation succeeds with citations to both sources. Single topics, comparisons and source follow-ups use the study API when configured. A disconnected browser uses the same curated material. The dynamic mode line reports the latest answer path.

## Draft

Use an isolated Netlify preview site with available quota and a securely bound NETLIFY_AUTH_TOKEN and NETLIFY_SITE_ID. Install the official Netlify CLI. Run python preview/netlify_draft.py to check staging. Add --deploy-draft to create a unique draft URL. No production flag, repository build, functions or database are needed. Only public content belongs here. Anyone with the link may read it. Check the resulting URL on a phone and verify the mode line before sharing.

For the API variant, serve alpha_server:application with a WSGI server from source/backend behind an HTTPS gateway with connection timeouts, 4 KiB request limit, per-client throttling and disabled request body logging. Include the alpha directory at the repository root. Use a dedicated staging host without production variables. Pass --api-host followed by its hostname to the draft command for a same-origin rewrite. Only use this proxy for public notes. The app allows 60 POST attempts per minute per worker. Direct WSGI hosting serves both the UI and API without a rewrite.

## Optional authenticated inference

Keep ALPHA_GPT unset for zero model spend. For an explicitly funded private session, use the direct WSGI site behind an authenticated gateway with CSRF protection. Strip incoming Authorization, inject a random ALPHA_GATEWAY_TOKEN of at least 32 characters as a bearer only after authenticating the tester, and block direct origin access. Notify testers that their questions and selected public notes will go to OpenAI. Use a dedicated OPENAI_API_KEY, an absolute persistent AI_USAGE_SQLITE path on a single host and positive AI_TOTAL_CALL_LIMIT and AI_DAILY_CALL_LIMIT. Leave AI_USAGE_DATABASE_URL unset. Only then set ALPHA_GPT=enabled. The default model is gpt-4.1-mini. Reservations count failed calls too. These caps measure attempts, not currency. Citation validation checks IDs, not entailment. Model output requires review.

## Rollback

Disable inference and revoke the gateway token. Remove the draft in Netlify, take the staging WSGI service offline and return to a previously verified draft or the offline preview at ac5fc55. Retain the usage ledger. No production release, database changes or snapshot restoration are part of rollback.

## Separate R2 operator relay

Prefer the existing direct SigV4 instructions in R2_SNAPSHOT.md when an operator has secure signing bindings. Otherwise run snapshot_relay:application from source/backend in a dedicated temporary single-process WSGI service with the R2 environment configured there alone. Never attach this route to the preview. Require HTTPS, restrict ingress to the sender, cap bodies at 512 MiB, allow streaming and long timeouts, disable body and authorization logging, and use private temporary storage large enough for extraction. Verify request and storage quotas first.

Set RELAY_MANIFEST_SHA256 from a trusted checksum list and RELAY_EXPIRES to a Unix timestamp within one hour. Bind a fresh random RELAY_TOKEN of at least 32 characters to the service and to the sending environment via its secure host-specific authorization binding. Set RELAY_HOST on the sender to the exact trusted hostname. Run python source/backend/snapshot_relay.py ARCHIVE MANIFEST with the private files as arguments. The sender refuses redirects. The service verifies the pinned manifest, archive, extracted inventory and R2 readback before returning 204. One success locks the process. Tear down immediately and revoke the token even on error. Restarting clears the process lock. Require an independent restore and retrieval check before relying on R2. Keep all existing backups.
