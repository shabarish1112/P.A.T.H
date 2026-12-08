## Verified release — 8 December 2026

Production https://path-lilac.vercel.app is READY on75058de, deployment dpl_9fnd1ifYVD7qWEVQ4sJb6VpyPAtg (https://pat-asa8bbjjc-red-7f6a.vercel.app). All five CI jobs passed in run47987844971:289 backend tests/88.21% coverage,111 frontend tests/87.98% lines, secret scan, Docker builds and3CI browser checks. Local lint/format/build and10API-client tests passed. Strict real-browser51-route/28-viewport audit passed with zero data alerts, JavaScript errors or document overflow. Public browser smoke passed8.7s; actual login/deep links/readiness/font200 and protected APIs401, with nosniff headers.

The premature8s aggregation timeout is corrected with a bounded60s financial/profile read budget; cancellation and ordinary8s request budgets remain. Cold aggregation latency still needs optimization. Earlier audit passes did not assert absence of data alerts; the strengthened gate does. The first follow-up CI flagged a public commit SHA; switching the status JSON to a short public ID resolved it without scanner exclusions or rule changes.

Preservation rechecked:31 canonical source counts, both200000-transaction datasets and75605873439paise match the original snapshot; original selection/model pointers unchanged;13 permission-denial probes and historical artifact hashes passed. Consumed ML benchmarks were not reevaluated or promoted.

Post-deploy error/fatal log query returned no groups during the short15-minute query window; this is not long-term monitoring. No external log drains configured. Authenticated hosted workflows, production-scale load, full accessibility and container image CVE scans remain unverified. Remote workers and remaining durable forensic/research/national dispatch are unfinished. This is a verified deployed rectification batch, not full completion of the seventeen-phase programme.

# Rectification delivery checkpoint — 8 December 2026

The verified rectification batch is deployed at https://path-lilac.vercel.app (99a7b45). The seventeen-phase master programme remains partially complete; this report is not a government operational-readiness certificate.

Implemented: exact paise CSV validation and display; safe authentication return URLs and confirmed logout; combined anomaly filtering/sorting/formula-safe exports with dataset/model-version isolation; selected-run investigation/reviews; duplicate-safe KPIs and latest-decision yield; dataset reselection restoring published results; durable Mongo screening worker with bounded admission, heartbeat, recovery and cancellation; immutable paginated case blocks with legacy compatibility; provenance and cash-generation caching; compatible dependency security patches.

Exact deployed-commit CI:289 backend tests,88.21% coverage;107 frontend tests,87.97% line coverage; all five jobs passed, including three standard browser tests. Actual public browser smoke passed. Local populated upload/three-model screening/filter/export/version-specific review and multi-role case workflows passed. Separate-process worker crash/retry/duplicate-delivery and isolated encrypted backup restoration passed.

The latest local route report exposed six data-loading timeouts despite no JavaScript crashes or overflow. The old browser assertion did not reject data alerts. A scoped60-second read budget for expensive financial/profile aggregations and strict data-alert assertions passed a fresh real51-route/28-viewport audit with zero data alerts; do not interpret the earlier green audit as proof those six pages loaded. Cold aggregations still require performance work.

Preservation checks:31 canonical source collection counts, both200000-transaction datasets and75605873439paise unchanged.13 permission denial probes passed. Historical consumed holdouts and model artifacts were preserved without reevaluation or promotion.

Readiness: suitable for an academic/portfolio demonstration with disclosed synthetic data and limitations; core screened-payment and case workflows have functional evidence. Research promotion gates failed; national real-world accuracy is unknown. Government operational deployment requires the unfinished controls and infrastructure listed in REMAINING_LIMITATIONS.md. Authenticated hosted use, complete accessibility and production load are unverified.

Changed source spans backend schemas/routes/repositories/services/worker, frontend authentication/explorer/currency/API controls, regression/browser tests, Compose and operational configuration, OpenAPI and licensing documentation. No redesign or light-theme restoration was introduced.

See TEST_RESULTS.md, DEPLOYMENT_REPORT.md and EXECUTION_STATE.json for evidence and the exact resume checkpoint.

## Changed tracked files in the release

- `.github/workflows/ci.yml`
- `.secrets.baseline`
- `README.md`
- `backend/.env.example`
- `backend/app/core/config.py`
- `backend/app/db/mongo.py`
- `backend/app/government/active.py`
- `backend/app/government/investigations.py`
- `backend/app/model_worker.py`
- `backend/app/repositories/anomalies.py`
- `backend/app/repositories/models.py`
- `backend/app/repositories/reviews.py`
- `backend/app/routes/anomalies.py`
- `backend/app/routes/datasets.py`
- `backend/app/routes/investigations.py`
- `backend/app/routes/models.py`
- `backend/app/routes/reviews.py`
- `backend/app/routes/transactions.py`
- `backend/app/schemas/analytics.py`
- `backend/app/schemas/anomalies.py`
- `backend/app/schemas/transactions.py`
- `backend/app/services/analytics_service.py`
- `backend/app/services/anomaly_service.py`
- `backend/app/services/dataset_service.py`
- `backend/app/services/insight_service.py`
- `backend/app/services/model_service.py`
- `backend/app/services/review_service.py`
- `backend/app/services/transaction_service.py`
- `backend/scripts/provision_mongo.py`
- `backend/tests/conftest.py`
- `backend/tests/test_anomaly_explorer.py`
- `backend/tests/test_automatic_models.py`
- `backend/tests/test_bundle.py`
- `backend/tests/test_dataset_validation.py`
- `backend/tests/test_investigations.py`
- `backend/tests/test_model_worker.py`
- `docker-compose.prod.yml`
- `docker-compose.test.yml`
- `docker-compose.yml`
- `docs/FINAL_COMPLETION/DEPLOYMENT_REPORT.md`
- `docs/FINAL_COMPLETION/EXECUTION_STATE.json`
- `docs/FINAL_COMPLETION/FINAL_COMPLETION_REPORT.md`
- `docs/FINAL_COMPLETION/MASTER_ISSUE_REGISTER.md`
- `docs/FINAL_COMPLETION/REMAINING_LIMITATIONS.md`
- `docs/FINAL_COMPLETION/RESUME.md`
- `docs/FINAL_COMPLETION/SCREENSHOT_INDEX.md`
- `docs/FINAL_COMPLETION/TEST_RESULTS.md`
- `docs/licenses/npm.json`
- `docs/openapi.json`
- `frontend/e2e/final-audit.spec.js`
- `frontend/e2e/investigations.spec.js`
- `frontend/e2e/local-auth.js`
- `frontend/e2e/rectification.spec.js`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/src/App.jsx`
- `frontend/src/components/AutomaticAnalysis.jsx`
- `frontend/src/components/Layout.jsx`
- `frontend/src/contexts/AuthContext.jsx`
- `frontend/src/hooks/data.js`
- `frontend/src/index.css`
- `frontend/src/lib.js`
- `frontend/src/pages/Anomalies.jsx`
- `frontend/src/pages/Control.jsx`
- `frontend/src/pages/Dashboard.jsx`
- `frontend/src/pages/Investigation.jsx`
- `frontend/src/pages/Login.jsx`
- `frontend/src/services/api/client.js`
- `frontend/tests/Rectification.test.jsx`
- `frontend/tests/apiClient.test.js`
- `frontend/tests/money.test.js`
- `scripts/npm_licenses.mjs`
