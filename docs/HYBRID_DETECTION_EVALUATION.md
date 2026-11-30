# Rule, ensemble and hybrid results

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

| Detection source | Precision | Recall | F1 | FPR |
| --- | --- | --- | --- | --- |
| deterministic_rules | 1.0 | 0.583333 | 0.736842 | 0.0 |
| equal_weight_ensemble | 0.511706 | 0.53125 | 0.521295 | 0.043923 |
| hybrid_rules_plus_ml | 0.550769 | 0.621528 | 0.584013 | 0.043923 |

Rules inspect supplied arithmetic, allocations, certified amounts, reference reuse and approved hours. They are deterministic validations, not ML predictions. Equal-weight normalized ranks are fixed across aligned selected models. The hybrid uses rule OR ensemble evidence; it adds false positives and does not outperform rules here. No superiority is assumed. Validation-selected arbitrary weights and separate graph-enhanced ensembles were not executed or retrofitted after seeing test results.
