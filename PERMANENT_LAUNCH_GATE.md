# Permanent launch acceptance gates

Baseline: 2027-01-01. Production and isolated Alpha deployments are live, but this does not establish conversational readiness. Production PostgreSQL free instance expires 2027-01-28 07:39 UTC. Production OpenAI and R2 environment key names exist; values and connectivity are not verified. Alpha only has ALPHA_GPT configured.

## Mandatory gates

- [ ] Recoverable encrypted database backup in durable private storage, independent key custody, checksum and isolated restore test.
- [ ] Verify private library archive upload, readback checksum, inventory and isolated restore. Preserve original. Respect source-specific reuse rights.
- [ ] Select durable database and hosting with owner-approved recurring costs; test migration and rollback before expiry. No production migration without approval.
- [ ] Authenticated GPT gateway, per-user authorization, durable atomic usage ledger, bounded requests, rate limits and spending controls. No public paid endpoint until tested.
- [ ] Consent-based memory, account isolation, export/delete, retention policy and privacy notice.
- [ ] Real multilingual conversation and citation tests, academic review, medical safety and clear evidence limitations.
- [ ] Mobile browser testing, accessibility, failure handling, monitoring and incident response.
- [ ] Verify dependency/security scans, secret handling, backup recovery and load limits.
- [ ] Owner sign-off on domain, hosting, recurring spend, privacy and commercial data rights.

No gate is passed merely because code exists or a simulated test succeeds. Record commit, environment, test date and reproducible evidence for each pass. No additional purchases, production deployment, credential disclosure or unrestricted public GPT access are authorized by this document.
