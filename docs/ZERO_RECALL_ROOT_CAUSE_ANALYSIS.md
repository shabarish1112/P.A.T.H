# Confirmed root causes: original zero-recall benchmark

The original result is preserved unchanged. This five-positive test set is now diagnostic, not a fresh final holdout.

## Confirmed findings
- All 1000 unique labels align to the selected dataset; zero duplicate labels or unresolved transaction references.
- All 1000 survive settled-cash eligibility. Only six survive the 900-row hash sample: train 0, validation 1, test 5. Sampling excludes 994, not preprocessing or broken label joins.
- Every positive category is unusual_processing_hour. All five held-out positives have hour 2; none of the 26 model inputs represents hour. The numerical models cannot observe the defining condition.
- Higher scores correctly represent greater abnormality, and the strict threshold operator is > 0.95. Direction fixtures and preserved artifacts show no reversal.
- Unlabelled rows were assumed negative under the generator; they are not verified legitimate negatives.
- A single validation positive cannot establish stable thresholds or model selection.

## Individual held-out positives
| Model | Transaction | Source hour | Raw score | Normalized score | Rank / 300 | Detected |
|---|---|---:|---:|---:|---:|---|
| statistical | protected-case-1 | 2 | 1.247507 | 0.296667 | 220 | False |
| statistical | protected-case-2 | 2 | 1.653230 | 0.476667 | 157 | False |
| statistical | protected-case-3 | 2 | 0.972289 | 0.080000 | 271 | False |
| statistical | protected-case-4 | 2 | 1.687079 | 0.490000 | 153 | False |
| statistical | protected-case-5 | 2 | 0.901248 | 0.070000 | 277 | False |
| dif | protected-case-1 | 2 | 0.289623 | 0.420000 | 179 | False |
| dif | protected-case-2 | 2 | 0.303146 | 0.646667 | 90 | False |
| dif | protected-case-3 | 2 | 0.278326 | 0.266667 | 232 | False |
| dif | protected-case-4 | 2 | 0.293647 | 0.483333 | 156 | False |
| dif | protected-case-5 | 2 | 0.333411 | 0.950000 | 9 | False |
| eif | protected-case-1 | 2 | 0.337338 | 0.050000 | 288 | False |
| eif | protected-case-2 | 2 | 0.368536 | 0.350000 | 204 | False |
| eif | protected-case-3 | 2 | 0.340446 | 0.070000 | 276 | False |
| eif | protected-case-4 | 2 | 0.373313 | 0.386667 | 193 | False |
| eif | protected-case-5 | 2 | 0.344780 | 0.100000 | 267 | False |
| if | protected-case-1 | 2 | 0.375493 | 0.000000 | 299 | False |
| if | protected-case-2 | 2 | 0.439158 | 0.520000 | 158 | False |
| if | protected-case-3 | 2 | 0.374783 | 0.000000 | 300 | False |
| if | protected-case-4 | 2 | 0.434149 | 0.490000 | 165 | False |
| if | protected-case-5 | 2 | 0.392707 | 0.126667 | 255 | False |

## Interpretation
Poor ranks across thresholds demonstrate that lowering a cutoff alone is not an adequate repair. Financial characteristics, sampled histories and imputation are recorded in the restricted JSON audit. Missing certified_ratio is a further observability limitation; it does not explain processing-hour detection. No broad causal attribution is inferred.

## Next frozen experiment
Build a separate versioned multi-category controlled benchmark with explicit negatives, hard negatives, group-isolated chronology and a locked final holdout. Fit and choose features/configurations/thresholds using training and validation only. Keep the national dataset and every original model/evaluation untouched.
Exact original transaction identities remain in the restricted diagnostic and administrator laboratory; this aggregate report uses stable case aliases.
