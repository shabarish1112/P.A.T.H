# Model monitoring
GET /api/v1/forensics/monitoring is administrator-only and reports dataset-isolated feature/model/alert/review counts and persisted job status counts. New model metadata records preprocessing missingness, retained/constant columns and validation-versus-test raw-score KS distance. This is a distribution diagnostic without a p-value or automatic action.

Job stage text and processed counts reflect real work. Cancellation is checked during history scans, entity extraction, between model fits and at inference batch boundaries. Failed jobs leave active models and original source data intact. Dataset leases bound simultaneous research work.

There is no automated drift-triggered retraining, production alerting, distributed worker recovery, GPU scheduler, load certification or calibrated false-positive target. In-process tasks and two-hour leases need an operational worker/recovery design before deployment.

