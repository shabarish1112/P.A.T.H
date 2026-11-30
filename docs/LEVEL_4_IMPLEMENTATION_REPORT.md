# Level 4 implementation checkpoint — 27 November 2026

**Status: partially complete synthetic forensic research platform. No production or real-world fraud certification.**

## Integrated vertical slices
The existing financial workspace and legacy automatic screening remain intact. The forensic laboratory adds seven separate analytical schemas, historical extraction, train-only median imputation/robust scaling, chronological train/validation/test partitions, CPU IF/hyperplane EIF/random-representation DIF/statistical baseline, frozen validation score normalization, JSON artifact integrity checks, persisted jobs/cancellation, registry/activation history, threshold revisions, batched inference, correlated detections, contextual evidence and append-only human review.

Routes: /forensics/lab, /forensics/alerts, /forensics/alerts/:identity, /forensics/graph. ML Control Center, Anomaly Explorer and contractor profiles link to these workflows. Evaluation uses a separate MongoDB identity; ordinary training never queries protected labels.

## Actual national execution
The original active source retains 939,116 canonical records and 200,000 financial transactions. A 90-observation smoke run preceded a 900-observation development benchmark. The development partition was 300 training / 300 validation / 300 test observations. Four detectors registered and batch inference created 66 individual model detections; this is not 66 verified issues. A separate 30-snapshot IF smoke run completed for each of six additional grains.

The 900-observation sample had zero protected positives in training, one in validation, and five in test. All four detectors had zero precision and recall at the validation-derived 95th-percentile threshold against the supplied test labels. Protected labels comprise 1,000 examples of one processing-hour scenario. Financial features intentionally exclude scenario/generator identifiers. These results do not validate detector efficacy. See MODEL_COMPARISON_REPORT.md for measured metrics.

## Resource constraint
The machine reported 8,243,508 KiB total and 803,088 KiB free physical memory before the representative run. A full 200,000-observation model benchmark was not run. No full-dataset accuracy, GPU or peak-memory result is claimed. Feature extraction streams projected cash history and bounds sampled snapshots; routine requests do not load the million-record ecosystem.

## Remaining requirements
Eight financial risk dimensions are not complete. Complex procurement/project metrics remain unavailable without source evidence. Graph reconstruction covers bounded stored award/ownership/project/tender links, not every proposed node/edge or national communities/betweenness. Seasonal/inflation adjustment, richer peer cohorts, unseen-contractor holdout and related-scenario group isolation require further work. Equal-weight ensembles are diagnostic comparisons, not activated ensemble artifacts. Only transaction labels exist; other grain quality is unlabeled. Model list limits, local JSON storage, in-process background tasks and lease recovery need production operational hardening. All requested A–H browser substeps and Level 3 acceptance chains are not claimed complete unless separately evidenced.


## Final verified checkpoint — 29 November 2026

- Full backend regression: 176 passed, 90.26% coverage. After final concurrency/scoring changes, all 19 focused forensic regressions passed.
- Full frontend regression: 65 passed, 86.30% statement / 79.96% branch / 87.87% line coverage; configured gates unchanged.
- Mypy: 102 source files passed. Ruff lint and formatting: 147 files passed. Frontend lint, formatting and production build passed. Git diff whitespace check passed.
- Actual Edge forensic workflows: four passed without retries in 50.7 seconds. Coverage limits are in BROWSER_VERIFICATION_REPORT.md; this is not every A–H substep.
- Real security checks: six prohibited runtime/evaluator operations denied; 1,000 protected labels remain isolated. All 30 registered artifact checksums verified.
- Final additive forensic state: 1,080 feature snapshots, 30 model versions across smoke/development/browser runs, 77 model detections, two review revisions. Existing source counts, national cash and protected 200,000-transaction baseline remain unchanged.

Level 4 remains partially complete. The principal scientific blocker is an inadequate one-category synthetic label set and zero recall at the selected threshold; the platform must not be presented as a validated fraud predictor. Full-dataset/model-resource certification and the explicitly listed analytical/production features remain open.
