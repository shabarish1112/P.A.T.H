# Measured model comparison: 900 snapshots

Identical chronological 300/300/300 train/validation/test split; 26 allowlisted transaction features. No test threshold tuning.

| Model | Precision | Recall | F1 | PR-AUC | AP | FPR | P@20 | Train s | Score s | JSON bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dif | 0.000000 | 0.000000 | 0.000000 | 0.025323 | 0.038939 | 0.027119 | 0.050000 | 0.2393 | 0.2758 | 301380 |
| eif | 0.000000 | 0.000000 | 0.000000 | 0.009507 | 0.011531 | 0.050847 | 0.000000 | 0.3485 | 0.1744 | 673240 |
| if | 0.000000 | 0.000000 | 0.000000 | 0.009759 | 0.012665 | 0.071186 | 0.000000 | 0.2923 | 0.1494 | 143636 |
| statistical | 0.000000 | 0.000000 | 0.000000 | 0.010692 | 0.013108 | 0.074576 | 0.000000 | 0.0044 | 0.0006 | 85599 |

Training had zero labels, validation one and test five (0%, 0.333%, 1.667%). All 1,000 source labels describe unusual_processing_hour. The financial/contextual detectors did not recover the held-out positives at the validation 95th-percentile threshold. None is selected as a validated production detector. DIF P@20 = 0.05 is one observed label in the top 20, not a guarantee.

API benchmark wall time: 45.108s including extraction, registration, protected evaluation and inference. Score seconds cover validation plus test. Raw evidence: .local/level4-benchmark-transactions-900.json. Peak memory was not measured. Full-dataset execution was deferred with only about 0.8 GiB free RAM.

Each other grain completed a separate 30-snapshot IF smoke run; execution is verified, labeled quality is unavailable.

## Level 4.1: separate locked controlled cohort

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

| Model | Seed | Group | Train/val/test | Test positive | Threshold | TP | FP | TN | FN | P | R | F1 | AP | PR-AUC | ROC-AUC | FPR | P@50 | Train seconds | Score seconds | Isolated peak memory |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| if | 42 | combined | 2828/2292/3612 | 288 | 0.650153 | 211 | 1570 | 1754 | 77 | 0.11847 | 0.73264 | 0.20396 | 0.11749 | 0.11595 | 0.65741 | 0.47232 | 0.1 | 1.5014 | 1.2417 | not measured |
| if | 77 | combined | 2828/2292/3612 | 288 | 0.500218 | 267 | 2529 | 795 | 21 | 0.09549 | 0.92708 | 0.17315 | 0.11081 | 0.11149 | 0.64224 | 0.76083 | 0.1 | 0.784 | 2.0066 | not measured |
| if | 113 | combined | 2828/2292/3612 | 288 | 0.500218 | 258 | 2412 | 912 | 30 | 0.09663 | 0.89583 | 0.17444 | 0.10927 | 0.10819 | 0.63578 | 0.72563 | 0.12 | 2.1713 | 1.7622 | not measured |
| eif | 42 | combined | 2828/2292/3612 | 288 | 0.900044 | 138 | 139 | 3185 | 150 | 0.49819 | 0.47917 | 0.4885 | 0.45584 | 0.4562 | 0.77959 | 0.04182 | 0.88 | 1.0752 | 0.7638 | not measured |
| eif | 77 | combined | 2828/2292/3612 | 288 | 0.900044 | 138 | 124 | 3200 | 150 | 0.52672 | 0.47917 | 0.50182 | 0.43737 | 0.43706 | 0.78206 | 0.0373 | 0.76 | 1.1219 | 0.9673 | not measured |
| eif | 113 | combined | 2828/2292/3612 | 288 | 0.900044 | 135 | 136 | 3188 | 153 | 0.49815 | 0.46875 | 0.48301 | 0.4405 | 0.44114 | 0.77246 | 0.04091 | 0.8 | 0.4963 | 1.6461 | not measured |
| dif | 42 | combined | 2828/2292/3612 | 288 | 0.850065 | 134 | 544 | 2780 | 154 | 0.19764 | 0.46528 | 0.27743 | 0.30808 | 0.30853 | 0.70889 | 0.16366 | 0.66 | 0.4925 | 1.0107 | not measured |
| dif | 77 | combined | 2828/2292/3612 | 288 | 0.850065 | 95 | 301 | 3023 | 193 | 0.2399 | 0.32986 | 0.27778 | 0.24021 | 0.23073 | 0.70228 | 0.09055 | 0.44 | 0.1785 | 0.3823 | not measured |
| dif | 113 | combined | 2828/2292/3612 | 288 | 0.850065 | 100 | 565 | 2759 | 188 | 0.15038 | 0.34722 | 0.20986 | 0.17518 | 0.17564 | 0.62863 | 0.16998 | 0.38 | 0.2647 | 0.3186 | not measured |
| statistical | 42 | combined | 2828/2292/3612 | 288 | 0.900044 | 138 | 139 | 3185 | 150 | 0.49819 | 0.47917 | 0.4885 | 0.47971 | 0.4574 | 0.77669 | 0.04182 | 0.84 | 0.0397 | 0.1165 | not measured |
| statistical | 77 | combined | 2828/2292/3612 | 288 | 0.900044 | 138 | 139 | 3185 | 150 | 0.49819 | 0.47917 | 0.4885 | 0.47971 | 0.4574 | 0.77669 | 0.04182 | 0.84 | 0.0474 | 0.1101 | not measured |
| statistical | 113 | combined | 2828/2292/3612 | 288 | 0.900044 | 138 | 139 | 3185 | 150 | 0.49819 | 0.47917 | 0.4885 | 0.47971 | 0.4574 | 0.77669 | 0.04182 | 0.84 | 0.1331 | 0.109 | not measured |

This is a different benchmark, not an apples-to-apples improvement over the preserved original zero-recall table. Primary selection used validation; the slightly higher held-out F1 of another seed did not replace it. AP is average precision; PR-AUC is trapezoidal area over the actual precision-recall curve. No ordinary accuracy headline is used. Per-model isolated peak memory was not measured.
