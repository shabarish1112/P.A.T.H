# Implementation status

## Level 4 checkpoint — 29 November 2026

Level 4 is partially complete as a synthetic forensic research platform. Seven separate feature schemas and integrated IF/EIF/DIF/statistical pipelines, chronological evaluation, JSON registry, research activation/rollback, threshold history, batch inference, correlated alerts, historical relationship evidence and human reviews are implemented. See LEVEL_4_IMPLEMENTATION_REPORT.md and MODEL_COMPARISON_REPORT.md.

The actual 900-snapshot run used 300/300/300 chronological observations and created 66 individual model detections. Each other grain completed a separate 30-snapshot IF execution check. All 1,000 protected labels represent unusual processing hour; all four models had zero recall at the selected threshold against the five test labels. No validated production detector or real-world fraud accuracy is claimed. Full-dataset execution was deferred due to limited available memory. Remaining graph, risk, peer/seasonal evaluation and production limitations are explicitly recorded.

## Level 3 checkpoint, 27 November 2026

Integrated financial intelligence is implemented as documented in [LEVEL_3_IMPLEMENTATION_REPORT.md](LEVEL_3_IMPLEMENTATION_REPORT.md). This includes canonical cash, budgets, flow, statements, procurement, project evidence, invoice ageing, exceptions, research risk, stored relationships and point-in-time features. Level 3 is partially complete: full eight-dimension risk, expanded entity features, comprehensive graph analysis, all eight end-to-end acceptance chains and production certification remain outstanding. This status supersedes earlier statements that these financial modules are entirely absent.

Level 2 is partially complete as a synthetic national demonstration; it is not certified production-ready.

The national 939,116 source records remain unchanged. Published additive enrichment adds 56,400 lifecycle collection rows, 24,000 document revisions and 100 audit observations. Contractor profiles now expose historical business evidence and comparison. Authenticated compliance and document pages support real persisted operations and immutable history; the compliance snapshot distinguishes latest-state counts from event counts.

Full global filtering, all requested lifecycle/entity event types, statutory policy coverage, every financial/document chain and deployment certification remain incomplete. See LEVEL_2_COMPLETION_REPORT.md for the requirement-by-requirement matrix, exact counts, evidence and outstanding criteria. See RUN_NATIONAL_DEMO.md for reproducible commands. This supersedes earlier notes claiming compliance/documents were wholly absent.

Verified: 144 backend tests, 91.72% coverage; 50 frontend tests, all coverage gates; strict typing for 88 files; Ruff lint/format for 128 files; frontend lint/build; actual Edge national and closure workflows; database readiness. Published seed plus original source: 1,019,616 records. Final operational snapshot including test case revisions: 1,019,625 records.


## Level 4.1 measured closure - 29 November 2026

Decision C: research quality remains insufficient. The diagnostics and controlled research workflow are implemented; this is not a production or real-world fraud-validation claim. See [LEVEL_4_1_COMPLETION_REPORT.md](LEVEL_4_1_COMPLETION_REPORT.md).

The original zero-recall benchmark is unchanged. A separate sealed 8,732-record cohort supports nine observable synthetic categories and explicit legitimate controls. A 25-candidate, three-seed validation search selected a statistical detector; held-out precision 0.498195, recall 0.479167, F1 0.488496. No research candidate was registered or activated. The test set is consumed and cannot be reused for tuning. Primary misses include all 96 frequency cases; 109 documented unusual controls were falsely flagged.

Verified: 187 backend tests, 89.41% coverage; 70 frontend tests with coverage gates; after the simulator refresh fix, five focused frontend tests and production build/lint passed again. Strict typing passed for 108 application files. Actual Mongo checks denied runtime truth reads, evaluator writes and source writes; 25 candidate checksums matched. Both original datasets retain 200,000 transactions; canonical cash remains 75,605,873,439 paise. Browser scope and limitations are recorded in BROWSER_VERIFICATION_REPORT.md.

Pending research: adequate frequency/context features, independent generator/template/unseen-entity holdouts, additional source-supported categories and full national execution under bounded memory. Decision C does not close all requested Level 4.1 efficacy criteria.

## Level 4.2 and Level 5 final verification — 2026-11-30

Implemented separate versioned national observations, bounded full-population IF/EIF/DIF research scoring and a DB-backed, scoped investigation workflow. Full national processing covers 200,000/200,000 eligible transactions with no exclusions. Controlled confirmation results remain below promotion recall gates; no model activated. See LEVEL_4_2_COMPLETION_REPORT.md and LEVEL_5_IMPLEMENTATION_REPORT.md.

Final backend: **219 passed**, 87.83% coverage, 119.86 seconds. Ruff passed across app/scripts/tests; mypy passed 114 source files. Frontend: **94 passed**, 87.20% line coverage (86.02% statements); production build passed. Real Edge A–J workflow and the corrected custody/mobile check passed separately with zero retries. Actual MongoDB permission/data/checksum verification passed. Updated OpenAPI includes investigation routes. No new dependency was introduced for this phase.

This is a functional synthetic investigation demonstration, not full enterprise closure. Aggregate child caps, local disk/in-process jobs, missing accounting-policy inputs, no independent national outcome accuracy, no legal custody certification and incomplete cloud backup/load tests remain. The public cloud database is distinct from the local million-record simulation; code publication does not transfer local data, users, model artifacts or private credentials.


### Published release and follow-up security verification — 2026-11-30

The existing public website `https://path-lilac.vercel.app` was updated from GitHub main. Commit `6982549` passed all five GitHub Actions jobs: backend, frontend, secret-scan, Docker build and Docker end-to-end. The public Edge smoke test passed on that production alias. It verifies login/deep-link rendering, Inter loading, responsive overflow, readiness and unauthenticated investigation denial; it does not authenticate as a production user.

After the final development-tool patch, the local full backend suite passes 222 tests with 87.86% coverage. Both pinned Python lock audits report no known vulnerabilities, and dependency compatibility passes. Research/full-national job submissions reject on Vercel before creating incomplete work; persistent-worker deployment remains separate. Local data, users, protected labels and model artifacts have not been migrated to the cloud database.
