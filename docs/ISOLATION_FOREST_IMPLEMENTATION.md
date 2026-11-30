# Isolation Forest implementation
New research IF fits scikit-learn IsolationForest only on training observations. Configurable trees, max_samples, max_features and seed are supported; CPU n_jobs=1 deliberately bounds resources. Input features use persisted training preprocessing.

The serialized JSON contains feature indices, split thresholds, child pointers, leaf populations and sample size. Inference computes adjusted path lengths and 2^(-mean depth/c(sample size)); larger scores mean more abnormal observations. A deterministic regression compares exported-tree scores against negative sklearn score_samples, including feature subsampling.

No Python pickle is loaded. Validation raw scores define a frozen empirical CDF for comparable score direction. Threshold selection uses validation ranks, not test labels. Existing full-data exploratory IF remains distinct.

Reference: https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html

