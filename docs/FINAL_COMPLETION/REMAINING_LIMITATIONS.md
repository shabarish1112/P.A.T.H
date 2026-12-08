# Remaining limitations and release boundaries

Status: rectification in progress, 7 December 2026. This is not a production-readiness certificate.

- Remote persistent worker hosting has not been provisioned. Vercel model training and seven-file classifier training are explicitly disabled; ordinary CSV records can still be saved with an explanatory analysis status. Research and national processing retain existing Vercel guards.
- The new persistent Mongo-backed worker covers automatic IF/EIF-lite/DIF-lite and manual screening jobs. Forensic/research/national jobs still use local process execution. Seven-file classifier training remains synchronous on the persistent local backend. These are unfinished durable-job integrations, not external-service successes.
- Running worker failures fail safely and require an explicit retry. Queued requests survive restarts. Cancellation stops at safe model checkpoints, not during an individual estimator fit. Global serialization is deliberate for the 8 GB local machine; independent per-dataset parallel execution is not established.
- Case block storage must be enabled with INVESTIGATION_STORAGE_MODE=blocks only after provisioning append-only investigation_parts access. Existing deployments default to compatible inline revisions with an 8 MB byte guard, avoiding a permission-breaking rollout. Existing immutable history is never rewritten. Paginated section APIs are bounded; some command/financial/list paths still hydrate whole case aggregates and need further scaling work. Unreferenced blocks from failed revision commits require privileged maintenance, not runtime deletion.
- No authenticated hosted project account or privileged cloud database connection is available. Production role migration, authenticated hosted workflow verification and national dataset cloud publication remain unverified. No private data, labels, accounts or secrets have been migrated.
- Historical confirmation results failed promotion gates; national real-world accuracy remains unknown. Consumed holdouts were not rerun or tuned. No model is promoted by this rectification.
- Automated route checks and screenshots are not a complete WCAG audit or verification of every possible control/state. Dark-only appearance is preserved by prior user instruction.
- The latest full suites passed285 backend/100 frontend tests, with88.01%/87.93% line coverage. Subsequent cache changes have targeted regression coverage; CI must verify the exact release commit. Coverage remains below the aspirational90% target. Initial cold national aggregation is still slow; no production-scale load guarantee is made.
- No organisational MFA provider, antivirus service, legally certified custody system or outbound notification/email provider has been fabricated.

## Latest verification — 8 December 2026

Production99a7b45 is READY at https://path-lilac.vercel.app; CI47984707412 passed all5jobs (289backend88.21%,107frontend87.97%,3standardbrowser checks). Public deployment smoke passed7.9s; readiness/font/login200 and protected APIs401. No private data/accounts migrated.

A subsequent local audit exposed six premature8s client timeouts, despite the old test passing crashes/overflow. Scoped60s heavy-read budget preserves cancellation/default8s elsewhere. The stricter real browser rerun passed2.8minutes:51routes+28viewport checks, zero data alerts, JavaScript errors or document overflow. Cold aggregation speed is still a limitation; increased timeout alone is not a performance improvement. This follow-up is not yet deployed.
