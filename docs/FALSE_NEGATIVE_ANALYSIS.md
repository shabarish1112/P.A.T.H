# False-negative analysis

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

| Primary candidate error category | Observations |
| --- | --- |
| historical_amount | 18 |
| allocation_mismatch | 12 |
| invoice_net_inconsistency | 12 |
| payment_frequency | 96 |
| excess_certified | 12 |

Primary candidate is the frozen validation-selected statistical baseline. Full category counts use all held-out observations, not only the 25 UI examples. Per-record labels/IDs remain in restricted artifacts and administrator evidence pages. No difficult examples were deleted.

All 96 frequency-scenario observations were missed. Other misses include subtle historical amounts and mild ratio/arithmetic deviations. Raw global count windows lack sufficient cohort/seasonal opportunity normalization. Inference about causes remains a hypothesis supported by these measured errors, not causal attribution. Do not lower thresholds on this test set.
