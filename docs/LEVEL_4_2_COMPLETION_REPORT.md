# Level 4.2 measured completion — 2026-11-29

Implemented separate observable accounting, temporal/contextual, statistical and IF/EIF/DIF channels. Research quality and investigation workflow readiness are independent.

The independent-seed confirmation cohort has 8,732 controlled records: 2,828 train, 2,292 validation, 3,612 test; 288 test positives. Four configurations were selected from the earlier validation experiments, then frozen before the confirmation test was accessed through the separate evaluator identity. The primary channel was chosen by validation only: **rules**. Its precision is 1.0000, recall 0.5833, F1 0.7368. Full hybrid has precision 0.6988, recall 0.6285, F1 0.6618. Neither meets every promotion gate; no model was registered or activated.

| Channel | Precision | Recall | F1 |
|---|---:|---:|---:|
| temporal | 0.0959 | 0.6076 | 0.1656 |
| contextual | 0.0797 | 1.0000 | 0.1477 |
| rules | 1.0000 | 0.5833 | 0.7368 |
| if | 0.0933 | 0.9236 | 0.1695 |
| eif | 0.4395 | 0.4792 | 0.4585 |
| dif | 0.2004 | 0.3403 | 0.2523 |
| statistical | 0.4843 | 0.4826 | 0.4835 |
| ml_ensemble | 0.3392 | 0.5312 | 0.4141 |
| rules_plus_ml | 0.7511 | 0.5868 | 0.6589 |
| full_hybrid | 0.6988 | 0.6285 | 0.6618 |

These are controlled synthetic-template results, not independently confirmed fraud outcomes. The cohort uses an independent seed/groups but the same construction templates; unseen-template, entity or geography generalization is not established. Early members of labelled frequency bursts can be causally unobservable. Labels and unfavorable results were not rewritten.

The original zero-recall results, consumed Level 4.1 benchmark and protected baseline remain preserved. See FULL_NATIONAL_EXECUTION_REPORT.md for full-population execution and MODEL_PROMOTION_REPORT.md for the blocked decision.

Provenance correction: the consumed v2 generator manifest retains the 23-base-feature schema checksum, while the frozen protocol and actual model artifacts use 26 features. The manifest/results were not rewritten. The future generator now explicitly separates base and actual feature checksums; see HYBRID_PROVENANCE_ADDENDUM.md for verification of the executed artifacts.
