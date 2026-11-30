# Ensemble evaluation
Compatible models in a single research job share exactly the same dataset, entity grain, feature version and ordered snapshots. Each model's validation empirical CDF normalizes its scores. The job computes an equal-weight normalized-score ensemble and mean inter-model test score range. The pure aggregation function also validates nonnegative supplied weights.

Job records retain validation/test alert-volume diagnostics. Individual model detections remain available and are correlated rather than erased. No ensemble superiority is asserted; the current ensemble is not a separately deployable artifact and protected-label ensemble quality has not been established. Rank-based alternative selection and arbitrary cross-model/cross-scope aggregation are not enabled.

