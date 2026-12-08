# Verification results

## Completed evidence

- First frontend regression set: 94 passed, 87.13% line coverage (early edits included; not an immutable pre-change baseline).
- First complete backend regression after worker/case additions: 279 passed in 139.91 seconds, 87.58% coverage. Later changes require the final rerun.
- Targeted real component tests: Rectification + AppFlows, 20 passed before final dependency patches.
- Targeted worker/case tests: 40 passed before final compatibility/storage refinements.
- Real browser read-only audit: 51 routes at 1440 px and 28 additional checks covering four routes at 320/390/768/1024/1280/1440/1920 px. No JavaScript crashes, no main data alerts, no document overflow. Initial anonymous refresh 401 was expected. Saved 79 genuine local screenshots.
- Real multi-role browser workflow: two Playwright cases passed in 44.5 seconds. Existing isolated fixture exercised independent supervision, custody, recovery, exports and access denial; selected national dataset restored.
- Real MongoDB worker smoke: separate process exited after claiming work; stale claim marked failed; explicit retry completed; subsequent delivery did not create another model. Four synthetic payments in a separately provisioned test database; canonical settings/accounts untouched.
- Frontend production build and lint passed before final dependency patches. Build sizes then: main 195.95 KB, CSS 34.08 KB, router 40.61 KB, React 218.75 KB before gzip.
- Backend mypy: 115 source files passed before latest dashboard/compatibility edits. Ruff passed at recorded batch checkpoints.
- Locked Python vulnerability audit: zero known vulnerabilities. Final npm audit after compatible patches/removing the obsolete license utility: zero known vulnerabilities. Advisory checks are time-specific, not permanent guarantees.
- License policy: passed for 574 records using locked npm inventory and existing Python inventory.
- Secret detector self-check: caught three disposable planted findings; values suppressed.
- Development/test/production Compose configuration validation passed. This is not a production container-stack deployment.

## Final rerun in progress

Final serial frontend:24 files/100 tests passed in118.78s;87.93% lines,86.76% statements,81.93% branches,82.85% functions. Final complete backend before the cash-cache refinement:285 tests passed in224.56s,88.01% coverage. Final targeted anomaly/worker/case suite:68 tests passed, including immutable cash-generation cache reuse/new-build invalidation. Ruff and mypy115 pass. Frontend final lint/format/build pass; main197.59KB,CSS34.08KB,router41.03KB,React218.75KB beforegzip. Coverage remains below90%; thresholds were not lowered.

The prior backend failure came from a live evaluator URI inherited from API startup; conftest now forcibly isolates it. The isolated failing case passes. The contended frontend failure was not reproduced; the serial final suite passes. No test was disabled to pass these checks.

Real DB validation:13 permission denials passed, including update/delete denial for investigation_parts. All31 national source collection counts, both200000-row populations, selected dataset and75605873439paise match the before snapshot. Both8732-label protected benchmark populations,25 old experiment artifacts, four confirmation artifacts and three national artifacts verified without reevaluation.

Encrypted isolated backup roundtrip passed:7 synthetic collections,4 transactions,41200paise restored into a separate namespace. This does not establish a full national recovery objective.

Observed local API samples (10 each, sequential, not load testing):summary cold9266.22ms/warm p50 92.12ms before caching refinement; other endpoint p50 22.29–94.69ms. Small-sample p95/p99 are the observed maximum, not production capacity claims. Initial cold ledger scanning remains a limit. Private logs/evidence stay under.local.

Populated real browser workflow passed in12.0s on its persisted synthetic fixture: eight accepted payments, automatic IF/EIF-lite/DIF-lite completion, model+agency+amount filters, one-record matching CSV, selected EIF-lite investigation/review and back navigation. Original selection/model pointers restored exactly. It reproduced and fixed dataset re-selection hiding previously published results. First cold-worker attempt timed out; a subsequent test-selector mismatch was corrected to use accessible combobox names; neither is reported as a passed attempt.

## Release follow-up, 8 December 2026

Commit b2000c2 passed all five GitHub CI jobs (backend, frontend, secret-scan, Docker build and E2E), run47887777711. CI backend:287 passed,88.20% coverage. The committed-source local browser rerun passed all three cases in2.4minutes (51routes/28viewport checks plus multi-role case/custody/recovery checks), with original settings restored exactly.

Final visual review identified hidden fractional rupees. Shared currency formatting was corrected to preserve integer paise, including large safe-integer amounts; seven specific monetary regressions and the existing Rectification/AppFlows tests passed (27 total). Lint/build passed after this follow-up. The empty summary now distinguishes batch screening from separate financial/forensic channels, and singular result counts are corrected. These follow-up changes require a new exact-commit CI run before deployment.

Warm local observations after the cash-generation cache refinement (10sequential samples per endpoint, not a cold-start or load guarantee):summary p50 41.09ms / observed maximum56.54ms. Other endpoint p50 28.34–41.78ms. Initial cold ledger scan cost remains disclosed.

Final local audit harness now waits for API/database readiness and clears the password field before recording login failure context. A disposable local fixture credential captured by an earlier private failure snapshot was rotated, and saved diagnostic text was redacted; production credentials were not involved. The readiness-aware rerun passed both the full51-route/28-viewport audit and populated financial workflow (4.2minutes), restoring original dataset/model settings exactly.

Queue admission follow-up:manual durable requests preserve the prior single-run resource bound, and simultaneous automatic enqueues use a dataset-scoped lease. Fifteen worker/automatic regressions passed, including a four-thread duplicate-enqueue test; mypy115 passed. Exact final-commit CI remains the release gate.

## Latest verification — 8 December 2026

Production99a7b45 is READY at https://path-lilac.vercel.app; CI47984707412 passed all5jobs (289backend88.21%,107frontend87.97%,3standardbrowser checks). Public deployment smoke passed7.9s; readiness/font/login200 and protected APIs401. No private data/accounts migrated.

A subsequent local audit exposed six premature8s client timeouts, despite the old test passing crashes/overflow. Scoped60s heavy-read budget preserves cancellation/default8s elsewhere. The stricter real browser rerun passed2.8minutes:51routes+28viewport checks, zero data alerts, JavaScript errors or document overflow. Cold aggregation speed is still a limitation; increased timeout alone is not a performance improvement. This follow-up is not yet deployed.
