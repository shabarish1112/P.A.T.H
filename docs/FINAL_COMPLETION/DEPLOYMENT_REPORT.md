# Deployment status

No deployment of this rectification has yet been performed. Existing public target: https://path-lilac.vercel.app. Existing source baseline: 1d9ea5c.

Release gates: resolve current regressions; rerun full backend/frontend checks against final lockfile; inspect explicit staged diff/secrets; confirm immutable dataset invariants; commit verified source; push and inspect actual CI; deploy the verified commit; verify public health/login/font/deep links and actual deployment metadata. Authenticated hosted tests require a valid hosted account. Never equate local test success with cloud verification.

Database compatibility: default inline investigation revisions keep existing installations usable without a privileged migration. To enable block storage, a privileged operator must apply the additive insert/find/index privilege for investigation_parts, then set INVESTIGATION_STORAGE_MODE=blocks. Update existing deployment roles; Docker initialization files only affect new databases. Never grant update/remove on case history or evidence blocks.

Persistent local worker: configure the same authenticated MONGO_URI/MONGO_DB for API and worker, MODEL_EXECUTION_MODE=worker. In backend: .\.venv\Scripts\python.exe -m app.model_worker. Existing development, test and production Compose definitions include a model-worker service. Remote worker hosting remains unavailable; Vercel expensive training actions are disabled.
