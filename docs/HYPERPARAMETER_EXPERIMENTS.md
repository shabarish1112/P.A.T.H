# Actual bounded hyperparameter experiments

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

| Algorithm | Group | Seed | Trees | Samples | Feature fraction | Validation F1 | Training seconds | Artifact bytes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dif | combined | 77 | 32 | 128 | 1.0 | 0.37342 | 0.1785 | 250146 |
| eif | combined | 77 | 32 | 128 | 1.0 | 0.5251 | 0.393 | 453092 |
| eif | combined | 113 | 64 | 256 | 1.0 | 0.51351 | 0.4963 | 1235333 |
| if | basic | 42 | 100 | 128 | 1.0 | 0.22334 | 0.5148 | 308478 |
| if | combined | 77 | 200 | 256 | 0.75 | 0.28033 | 0.784 | 614624 |
| dif | combined | 113 | 64 | 256 | 1.0 | 0.32844 | 0.4461 | 852491 |
| if | history | 42 | 100 | 128 | 1.0 | 0.22334 | 0.5019 | 216893 |
| eif | combined | 42 | 64 | 256 | 1.0 | 0.53282 | 1.0752 | 1208900 |
| eif | combined | 77 | 64 | 256 | 1.0 | 0.53282 | 1.1219 | 1207976 |
| eif | combined | 113 | 32 | 128 | 1.0 | 0.44937 | 0.3177 | 454818 |
| statistical | combined | 42 | 32 | 128 | 1.0 | 0.53282 | 0.0397 | 34065 |
| if | context | 42 | 100 | 128 | 1.0 | 0.4 | 0.3314 | 54908 |
| statistical | combined | 113 | 32 | 128 | 1.0 | 0.53282 | 0.1331 | 34065 |
| statistical | combined | 77 | 32 | 128 | 1.0 | 0.53282 | 0.0474 | 34065 |
| if | combined | 42 | 200 | 256 | 0.75 | 0.27523 | 1.5014 | 629503 |
| dif | combined | 42 | 32 | 128 | 1.0 | 0.30041 | 0.1929 | 257588 |
| if | combined | 42 | 100 | 128 | 1.0 | 0.23044 | 0.6632 | 229256 |
| if | combined | 113 | 200 | 256 | 0.75 | 0.27336 | 2.1713 | 634904 |
| eif | combined | 42 | 32 | 128 | 1.0 | 0.49421 | 0.6745 | 558203 |
| if | ratios | 42 | 100 | 128 | 1.0 | 0.35944 | 0.3007 | 210908 |
| dif | combined | 77 | 64 | 256 | 1.0 | 0.31591 | 0.8375 | 858294 |
| if | combined | 77 | 100 | 128 | 1.0 | 0.2306 | 0.5168 | 221691 |
| dif | combined | 42 | 64 | 256 | 1.0 | 0.3481 | 0.4925 | 862041 |
| if | combined | 113 | 100 | 128 | 1.0 | 0.25823 | 0.5821 | 229847 |
| dif | combined | 113 | 32 | 128 | 1.0 | 0.34494 | 0.2647 | 251401 |

25 candidates were retained, including unsuccessful configurations. IF uses 100/200 trees, EIF 32/64 and DIF 32/64 total-tree budgets. Larger DIF uses six 20-dimensional representations and width 64; smaller DIF uses four 12-dimensional representations and width 32. CPU execution is bounded. Seeds 42/77/113 vary randomized algorithms; the statistical baseline is deterministic, so its three repeats are not independent randomized experiments. This is a prespecified small staged search, not exhaustive optimization or all suggested tree sizes.

Configurations, validation scores, checksummed JSON artifacts, split fingerprints and measured timings are immutable. Initial live candidates predate additional per-candidate environment fields; installed environment is verified separately, not retroactively invented. In-memory candidate cache recovery does not replace original outcomes.
