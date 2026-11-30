# Validation-only feature ablation

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

| Group | Trees | Validation precision | Recall | F1 | AP | Threshold |
| --- | --- | --- | --- | --- | --- | --- |
| basic | 100 | 0.12571 | 1.0 | 0.22334 | 0.12764 | 0.00044 |
| history | 100 | 0.12571 | 1.0 | 0.22334 | 0.10593 | 0.00044 |
| context | 100 | 1.0 | 0.25 | 0.4 | 0.34424 | 0.96859 |
| combined | 200 | 0.18703 | 0.52083 | 0.27523 | 0.15291 | 0.65015 |
| combined | 100 | 0.13591 | 0.75694 | 0.23044 | 0.12481 | 0.30031 |
| ratios | 100 | 0.28513 | 0.48611 | 0.35944 | 0.22856 | 0.78578 |

Basic timing/amount, financial ratios, historical behavior, reference/approval context and combined features were compared on validation only. Combined has two hyperparameter variants; these are not a perfectly single-factor ablation. No separate project/graph feature group is claimed. The final holdout never selected feature groups.
