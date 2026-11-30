# ML architecture
Legacy run_model and its existing charts/automatic workflow are preserved. The new forensic service has independent versioned snapshots, jobs, JSON artifacts, registry, activation history, threshold revisions, alerts, reviews and protected evaluations.

A research job pins the active government dataset and explicit date boundaries. Feature extraction never reads evaluation labels. Schemas are separate for transactions, invoices, contracts, contractors, projects, agencies and relationships. Training medians/scales and validation score references are persisted in the artifact and reused unchanged. Artifact checksums, fixed UUID-derived paths and JSON parsing avoid executable model deserialization.

Only administrators train, activate, change thresholds, infer or evaluate labels. Reviewers can inspect/export feature pages and record authorized reviews. Analysts see results and stored evidence. No GPU, separate graph database or new ML package is introduced. Background execution uses the existing application process with persisted checkpoints and a dataset lease; it is not a durable external worker queue.

