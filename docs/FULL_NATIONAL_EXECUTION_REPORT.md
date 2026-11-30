# Full national execution — 2026-11-29

Dataset: `39030076-9e22-4f97-9d16-ff4b0f186be1`; cutoff 2026-11-26. Source transaction population 200,000, eligible 200,000, excluded 0, processed 200,000. Deterministic historical pass completed in 540.081 seconds, producing 200,000 feature snapshots and 180,072 temporal observations. **Zero implemented accounting-rule findings** were produced. The temporal volume is noisy research output, not 180,072 verified discrepancies.

Job: `ea5d3d647a06f01a5867dfdde24cac829357c43f6bd44064301a79907b5359ec`.

The deterministic pass trains no model. Batches of 200 use a local SQLite spool and prior-day history; joined context must have existed by the transaction date. Publication is idempotent and caught failures can resume. Completed versions cannot be silently overwritten.

The separate bounded national ML pass completed in 128.214 seconds:

| Algorithm | Fit | Validation | Test | Inference | Alerts | Fit seconds | Score seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| if | 127941 | 26937 | 45122 | 200000 | 8334 | 0.326 | 23.276 |
| eif | 127941 | 26937 | 45122 | 200000 | 9507 | 0.324 | 31.669 |
| dif | 127941 | 26937 | 45122 | 200000 | 9475 | 0.831 | 49.394 |

Temporal train ends 2021-03-31; validation ends 2023-03-31; test ends at cutoff. Each detector uses 32 trees/128 samples, seed 42. DIF uses two representations, hidden dimension 16 and output dimension 8. The eight observable features comprise prior-payment history, amount ratios/frequency, amount log and hour cycles. The empirical validation-CDF threshold is >0.95, frozen without labels. Preprocessing/forests fit only training rows. All three algorithms scored all 200,000 observations; this is not 600,000 distinct transactions.

No national ground-truth labels were read, so national precision/recall/F1 are unknown. These fits were not registered or activated. No case, sanction or adverse decision was generated automatically. Peak process memory was not independently measured. Graph, procurement-policy and historical-compliance efficacy are not independently validated by this pass. Retention, advance-amortization and delegated-approval checks require missing policy inputs.

Local reproducibility artifacts are under `.local/national-detection` and `.local/level4-2-*.json`; they contain no public credentials but are deliberately Git-ignored. Existing completed artifacts remain immutable. Future matrix/protocol files are job-scoped to avoid cross-dataset overwrite.
