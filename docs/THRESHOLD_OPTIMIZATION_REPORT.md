# Validation threshold selection and capacity

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

Selected primary: statistical / combined / seed 42. Frozen normalized threshold: 0.900043630017; operator is strictly greater-than. Validation precision 0.600000, recall 0.479167, F1 0.532819, alerts 230.

Four validation objectives are implemented: balanced F1, high recall with at most 250 alerts/thousand, high precision and review-capacity constraints. The executed principal protocol used balanced F1. The administrator simulator recomputes actual stored validation scores at a requested threshold/capacity, including confusion counts and estimated review days. It never interpolates test performance. New thresholds cannot overwrite a qualified model after locked final evaluation; a new benchmark/model version is required.

Threshold ties and constant distributions use explicit strict comparisons. NaN, infinity, empty score arrays and misaligned labels are rejected. No final-test threshold was tuned.
