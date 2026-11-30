# Statistical baseline
The baseline uses the largest absolute deviation from the training median across observed schema features, normalized by training IQR. Missing values use training medians; wholly unobserved columns are excluded. If IQR is zero but rare nonzero observations exist, training standard deviation supplies a documented fallback; constant columns use scale one.

This is an interpretable robust median/IQR baseline, not a calibrated fraud score or universal robust-z threshold. Original outliers remain in the data. Frozen validation ranks and the same validation percentile threshold make comparison operationally consistent with IF/EIF/DIF. Contextual deviations attached to alerts are evidence comparisons, not claimed causal feature contributions.

