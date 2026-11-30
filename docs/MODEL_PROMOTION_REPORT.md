# Model promotion decision — 2026-11-29

**Not promoted.** The independent-seed confirmation experiment was evaluated once. Its primary channel was selected using validation, not the held-out test: rules, precision 1.0000, recall 0.5833, F1 0.7368. Recall misses the 0.70 gate. Full hybrid precision 0.6988, recall 0.6285 and F1 0.6618 also fails the recall target. Other channels fail one or more quality gates. See LEVEL_4_2_COMPLETION_REPORT.md for all ten measured channels.

National IF/EIF/DIF fitted 127,941 training records each and scored every eligible transaction. Their national efficacy is unknown because this pass did not read independent outcome labels. Those fits cannot substitute throughput for accuracy and were not activated. The old failed experiments and consumed benchmarks remain visible. No threshold was tuned on a consumed final test, and no fresh favorable holdout was generated to claim success.

The case-management workflow can operate on evidence-backed reconciliation observations independently of model quality. Research alerts remain explicitly restricted and can receive human validation without becoming verified violations or automatic sanctions. Further work requires a preregistered causal frequency study and independent outcomes/templates; do not reuse consumed test results for confirmation.
