# Automatic post-upload anomaly analysis

Both successful upload routes (`POST /api/datasets/upload` and `POST /api/datasets/bundle`)
now queue IF, EIF and DIF automatically. No model selection or additional Run action is
required. The seven-file bundle also retains its separate supervised training/scoring step.
A single CSV without labels cannot train a supervised fraud classifier.

The upload response includes `analysis_job`. It returns after ingestion; the anomaly models
run in a background worker sequentially to bound memory/CPU. Defaults are 200 trees, seed 42,
Top-K 50 per model (or all records when fewer than 50), and no optional UMAP. Feature
engineering is shared across the three runs. Labels remain evaluation-only for IF/EIF/DIF.

Each model retains its own run ID and alert list. All three must finish before IF becomes
the active dashboard result. IF is a stable baseline, not a winner selected using synthetic
labels. No ensemble or fraud probability is implied. Advanced manual controls remain
collapsed on ML Control for deliberate reruns with custom parameters.

Datasets and ML Control show automatic progress, completed models and errors. Datasets
refreshes after completion. A single **Retry automatic analysis** button reruns all three
after failure. `GET /api/models/automatic` returns the active dataset's latest automatic job;
`POST /api/models/automatic` queues a retry. Both require an authorized application account.
The existing `/api/models/jobs/{job_id}` endpoint also reports each completed model's run ID.

Work is bound to the uploaded dataset ID. An older waiting job stops when a newer upload
replaces its dataset, and running work cannot activate results against a different dataset.
Automatic jobs wait up to MODEL_LOCK_SECONDS for a busy model lease; duplicate queued
requests reuse the existing job. Heartbeats protect long-running model calculations.
Failed batches remove their own partial run/alert documents and keep the active result pointer
unchanged. Data outside ML_MAX_ROWS, or fewer than two accepted payments, produces a helpful
job failure while preserving the successfully uploaded data.

Jobs and progress persist in MongoDB; execution currently uses in-process FastAPI background
tasks. A worker/process restart does not resume computation. Startup recovery and stale-status
checks mark abandoned work failed after MODEL_LOCK_SECONDS, enabling the one-click retry.
Durable queue workers are still needed for restart-resilient production execution. Upload
requests must reach the normal backend, whose process must remain running after responding;
short-lived serverless invocation lifecycles do not provide that guarantee.

No environment changes or database privilege changes are needed beyond the existing jobs,
model-runs and dataset collections. No existing upload or account is deleted by this update.
