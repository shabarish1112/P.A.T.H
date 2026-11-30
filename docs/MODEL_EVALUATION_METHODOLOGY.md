# Model evaluation methodology
Default train cutoff 2021-03-31; validation cutoff 2023-03-31; test cutoff 2026-11-26. Seeded hash reservoirs sample each temporal partition without labels. Training fits preprocessing and detectors. Validation raw scores freeze empirical CDF normalization and the chosen operational percentile. Test labels never choose that threshold.

Protected evaluation occurs after registration through an admin-only endpoint and separate label-reader identity. Other unlabelled synthetic rows are treated as negative under the generator's closed-world label assumption, not as verified real negatives. Report sample counts/prevalence, precision/recall/F1, PR-AUC and average precision separately, ROC-AUC when both classes exist, FPR/FNR, P@K/R@K, confusion matrices and category recall. Curves are bounded to 100 points.

Current development split has 0/1/5 positives among 300/300/300 observations. This is insufficient for stable broad quality conclusions. Scenario IDs/groups and independent multi-category/entity labels are absent; grouped holdout and unseen-entity evaluation remain incomplete. No ordinary accuracy headline or real-world fraud claim is used.

