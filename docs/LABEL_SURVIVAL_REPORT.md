# Original label survival accounting

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

| Stage | Positive observations |
| --- | --- |
| protected_unique | 1000 |
| source_aligned | 1000 |
| eligible_settled_cash | 1000 |
| available_snapshot_entities | 6 |
| sampled_original_evaluation | 6 |
| excluded_by_sampling | 994 |
| excluded_by_preprocessing_rows | 0 |
| excluded_by_evaluation_join | 0 |

| Partition | Rows | Positive | Explicit negative | Unlabelled |
| --- | --- | --- | --- | --- |
| train | 300 | 0 | 0 | 300 |
| validation | 300 | 1 | 0 | 299 |
| test | 300 | 5 | 0 | 295 |

All 1000 labels align and survive settled-cash eligibility. Hash sampling retains six, with 994 outside the sample. Preprocessing imputes/drops columns but removes no sampled observations; no original evaluation label join was lost. The five-positive test set is now diagnostic only. The new cohort uses explicit construction labels and separate scenario groups.
