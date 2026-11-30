# Temporal leakage validation

## Level 4 checks

The forensic extension additionally checks actual joined payment settlement and knowledge dates against each observation, not only the final dataset cutoff. Same-day records cannot influence one another. Seeds choose a hash-reservoir sample within each chronological partition without reading labels. Training medians, scales and DIF representation statistics are frozen; validation alone defines normalized-score references. Batch-invariant inference is regression-tested. Missing source dates exclude an observation rather than inventing availability.

The 900-snapshot run has 300 train / 300 validation / 300 test observations; protected positives are 0/1/5. Repeated related-scenario group isolation and unseen-contractor holdout are not established. No test-label threshold optimization occurs.
Transaction history is strictly before the observation calendar day. Payment/source recorded dates must satisfy the knowledge cutoff, which cannot exceed observation date. Future records and protected evaluation labels are not queried. Materialized history uses the same eligible source collection as means and counts.

Independent tests add future transactions and verify snapshot identity and preceding counts remain correct. Raw and read-model fixture results agree. The split helper separates observations by date and rejects mixed datasets and impossible knowledge timestamps.

The actual 20-snapshot verification produced 14 training and six evaluation snapshots. IF and existing EIF-lite/DIF-lite adapters produced finite training scores on the six-feature matrix. This is input compatibility evidence only: held-out predictive quality, label calibration and fraud detection accuracy were not established.

