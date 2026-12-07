# P.A.T.H. - Public Anomaly Tracking Hub

**Live website:** [Open P.A.T.H.](https://path-lilac.vercel.app)

Use this permanent address to access the application. Sign in with your P.A.T.H. account; a Vercel account is not required.

P.A.T.H. is a research-grade anomaly-screening platform for public-fund disbursals. It sits **above** authoritative public financial management systems such as PFMS; it does not replace them and does not make legal, disciplinary, accounting, or fraud findings.

> **Core principle: Unusual != Fraudulent.** A model score is a screening signal for authorized human review.

## Current research and investigation workflows

The repository includes national financial/context observations, bounded IF/EIF/DIF
research, and a case command center with scoped investigator roles, source evidence,
independent supervision, custody history, recovery tracking and printable reports.
The local national demonstration processed all 200,000 eligible transactions. The
confirmation models missed promotion gates and remain experimental; no model was
activated. See [measured results](docs/LEVEL_4_2_COMPLETION_REPORT.md) and
[investigation capabilities and limits](docs/LEVEL_5_IMPLEMENTATION_REPORT.md).

The public deployment uses its configured cloud database. Publishing the code does
not transfer local datasets, accounts, protected labels or model artifacts. Large
national/research jobs require a persistent worker with local artifact storage;
Vercel request handlers are not a replacement for that worker.

## Prerequisites

- Python **3.14.x**
- Node.js **24.x** and npm bundled with Node
- MongoDB **8.2.x**
- Docker Engine 27+ and Docker Compose v2 (recommended)

## Verified runtime and pinned image versions

Local checks used Python 3.14.6, Node 24.19.0 and Docker CLI 29.6.1. The daemon was
unavailable. Container inputs are Python 3.14.0, Node 24.10.0, nginx-unprivileged
1.29.2, MongoDB 8.2.1, Redis 8.2.2 and Caddy 2.10.2, each pinned by digest.
Container vulnerability scans remain mandatory before publication.

## Docker quick start

Supported series: Python **3.14.x**, Node **24.x**, MongoDB **8.2.x** and Docker
Engine 27+ / Compose v2.24+. Dockerfiles pin exact image digests; Python locks pin
all artifacts with hashes. The local permission smoke also ran against MongoDB
8.3.8; the container and TLS checks must still pass on the deployment target.

On Windows generate private configuration with:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup-dev.ps1 -Docker
```

Otherwise copy `infra/mongo.env.example` to `infra/mongo.env` and `backend/.env.example`
to `backend/.env`. Generate unique random secrets and match the app password in the
backend URI to `PATH_APP_PASSWORD`; use host `mongo` and `HOST=0.0.0.0` in Docker.
Only Mongo receives its root credentials. Then:

```bash
docker compose up --build -d
docker compose exec backend python scripts/create_user.py --email you@example.com --role admin
```

Choose a password of 12-128 characters at the private prompt. Open
<http://localhost:5173>. No default user is shipped. Never distribute environment
files or data directories. Read [secret rotation](docs/SECRET_ROTATION.md) before
reusing a shared archive. Existing volumes need a privileged role migration; merely
changing initialization environment variables does not change database users.

## Manual quick start

On Windows run `setup-dev.ps1` without `-Docker`, then:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock
cd ..\frontend
npm ci
cd ..
.\start_path.bat
```

The launcher needs `mongod` on PATH, starts an authenticated loopback database and
checks readiness. From `backend/`, create the first admin using the command above
with `.venv\Scripts\python.exe` instead of `docker compose exec backend python`.
For Linux/macOS use `.venv/bin/python`, start Mongo with authentication and provision
the custom role with `scripts/provision_mongo.py` as a DB administrator. Start the
API with `python -m app.run` from `backend/`, then `npm run dev` from `frontend/`.
Vite proxies `/api` and `/health` to port 8000. Use only one startup method at a time.

## Environment matrix

| Variable | File | Consumed by | Required | Description |
|---|---|---|---|---|
| MONGO_ROOT_USER / MONGO_ROOT_PASSWORD | infra/mongo.env | Mongo only | yes | Bootstrap admin; never passed to backend |
| PATH_APP_USER / PATH_APP_PASSWORD | infra/mongo.env | Mongo only | yes | Custom application-role identity |
| MONGO_URI | backend/.env | Backend | yes | Authenticated least-privilege app URI; URL-encode passwords |
| JWT_SECRET | backend/.env | Backend | yes | At least 32 random bytes; rotate exposed keys |
| MONGO_DB / ENVIRONMENT / DOCS_ENABLED | backend/.env | Backend | no | Database and environment; production docs disabled |
| HOST / WORKERS | backend/.env | Uvicorn | no | Default 127.0.0.1 / 1; Docker binds all interfaces privately |
| FORWARDED_ALLOW_IPS | backend/.env | Uvicorn | proxy | Exact trusted proxy addresses; never * on a public edge |
| CORS_ORIGINS / CORS_METHODS / CORS_HEADERS | backend/.env | Backend | no | Explicit browser allowlists |
| JWT_ALGORITHM / ACCESS_TOKEN_MINUTES / REFRESH_TOKEN_DAYS | backend/.env | Backend | no | Signing algorithm and session limits |
| MAX_UPLOAD_MB / MAX_ROWS | backend/.env | Backend | no | Defaults 25 MB / 100000 rows |
| ML_MAX_ROWS / ML_N_JOBS / ML_UMAP_MAX_ROWS | backend/.env | Backend | no | Bounded model memory, CPU and sample size |
| MODEL_LOCK_SECONDS | backend/.env | Backend | no | Renewable lease duration, default 300 seconds |
| DATA_RETENTION_DAYS / AUDIT_RETENTION_DAYS | backend/.env | Backend / TTL | no | Defaults 365 days |
| CACHE_BACKEND / CACHE_TTL_SECONDS | backend/.env | Backend | no | Redis required for multiple workers |
| REDIS_PASSWORD | infra/redis.env | Redis only | production | Unique cache credential |
| REDIS_URL | backend/.env | Backend | Redis | Authenticated URI matching Redis password |
| MONGO_TLS_CA_FILE / MONGO_TLS_CERT_KEY_FILE | backend/.env | Backend | production | Internal CA and client identity |
| VITE_API_URL | frontend/.env | Browser build | no | Public origin only; never put secrets here |
| DOMAIN | .env | Caddy | production | Public hostname; no database credentials |

Production additionally requires `infra/redis.env` and TLS certificates. See
[deployment security](docs/DEPLOYMENT_SECURITY.md). Refresh-token replay revokes
sessions; role and active-state changes revoke sessions; password resets require
an authenticated password change at next login.

## Roles

- `analyst`: read transactions/anomalies/analytics; run models.
- `reviewer`: analyst capabilities plus review decisions.
- `admin`: reviewer capabilities plus dataset mutation, users, and audit logs.

### Separation of duties

If a reviewer records `Confirmed Finding` or `Escalated`, that same reviewer cannot change that case to a different status next. A different reviewer or an admin must record the next action. This rule is enforced in `backend/app/services/review_service.py`.

## Dataset

The bundled research CSV contains **4,000 synthetic rows** generated by `backend/scripts/generate_dataset.py`. It is for reproducible development/testing only and must never be represented as real government transactions.

Money is normalized to integer paise; transaction dates are stored as BSON dates. Uploads are versioned: a validated new version is inserted before the active dataset pointer is changed.

## Background-job choice

The MVP uses FastAPI `BackgroundTasks` because it keeps the deployment lightweight while the Mongo `locks` collection enforces one model run globally. Results are written under a new immutable `run_id` and only then is the active-run pointer switched. For sustained multi-instance/high-throughput workloads, replace the execution adapter with RQ/Arq/Celery while keeping the service/repository contracts; Redis is already supported for shared caching.

## Model semantics

- `if`: standard scikit-learn Isolation Forest baseline.
- `eif`: **EIF-lite research approximation** using deterministic random hyperplane projections before Isolation Forest; not a verbatim implementation of Hariri et al.
- `dif`: **DIF-lite research approximation** using deterministic randomized ReLU representations before Isolation Forest; not a verbatim implementation of Xu et al.

Risk labels are population-percentile labels, not fixed fraud thresholds: top 1% Critical, next 4% High, next 10% Medium, next 20% Low, remainder Normal. The alert budget is a separate Top-K operational cap.

## Architecture

```mermaid
flowchart LR
  UI[React 19 / Vite] --> API[FastAPI routes]
  API --> S[Services]
  S --> R[Repositories]
  R --> M[(MongoDB)]
  S --> ML[Pure ML/feature functions]
  ML --> S
  API --> SEC[JWT/RBAC dependencies]
  S --> C[Cache backend]
  C --> RM[Memory or Redis]
```

## Directory map

```text
backend/app/routes        HTTP only
backend/app/services      business rules
backend/app/repositories  Mongo access
backend/app/schemas       Pydantic contracts/enums
backend/app/ml            pure feature/model functions
backend/app/core          config/security/cache/logging
frontend/src/services/api authenticated API client
frontend/src/hooks        abort-safe data hooks
frontend/src/components   reusable UI primitives
frontend/src/pages        9 product views
infra                     Mongo/Caddy deployment config
docs                      API, privacy, model and deployment docs
```

## Quality commands

```bash
make lint
make test
make audit
make build
make e2e
```

Backend directly:

```bash
cd backend
ruff check .
ruff format --check .
mypy app
pytest
pip-audit -r requirements.lock
```

Frontend:

```bash
cd frontend
npm ci
npm run lint
npm run format:check
npm test
npm run build
npm audit --audit-level=high
ANALYZE=true npm run build
```

The visualizer writes `frontend/dist/stats.html`.

## Troubleshooting

- **Startup fails immediately:** required `MONGO_URI` or `JWT_SECRET` is missing/invalid. This is intentional fail-fast behavior.
- **401:** access token missing/expired and refresh cookie unavailable/revoked.
- **403:** authenticated role lacks the requested capability.
- **409 on model run:** another run holds the global Mongo lock.
- **409 on dataset upload:** an active dataset exists; admin must explicitly send `confirm_replace=true`.
- **429 on login:** five failed attempts occurred inside the 15-minute email+IP window.
- **Mongo ready check fails:** verify URI, credentials, TLS paths, and server reachability.

## Production TLS and Mongo encryption

See `docs/DEPLOYMENT_SECURITY.md`. `docker-compose.prod.yml` puts Caddy at the public edge, requires Mongo TLS inside the private network, and configures Redis for multi-worker cache coherence.

## Guided analysis and review

The dashboard's **Analysis summary** describes the active dataset and completed run in plain language, with links to up to five highest-ranked Critical records. `GET /api/analytics/insights` returns the narrative, complete alert counts, and observed comparison features. Text is generated deterministically from stored analysis results; no external language-model service is used. Feature comparisons provide context, not causal model attribution or proof of fraud. Critical priority follows the model's 99th-percentile threshold, including ties, within the returned alert budget.

Upload a CSV → run a model in **ML Control** → select a record in the summary or **Anomaly Explorer** → investigate → record a decision as a reviewer/admin → open **Review history**. The history table shows real saved decisions for the active run; it does not fabricate events or represent case assignments. The application context banner and empty states explain each step. Results from an older dataset are not shown as analysis of a new upload. Restart the backend after updating to expose the new endpoint.

## Vendor/agency profiles and optional Ollama

Open **Profiles** to examine vendor and agency payment histories, totals, saved alerts and review context. Investigation pages link to these profiles. A guided investigation assistant can select verified evidence through a local Ollama model, with clearly labeled deterministic fallback when the model is disabled or unavailable. It does not calculate fraud probabilities or change existing model scores.

See [setup, limits and verification](docs/PROFILES_AND_OLLAMA.md). Ollama is optional; enable it only after configuring a reachable server and a downloaded model in `backend/.env`.

## API reference

- `docs/API.md`
- `docs/openapi.json` generated by `python backend/scripts/export_openapi.py`
- `docs/PATH.postman_collection.json`

## License

MIT. See `LICENSE` and `THIRD_PARTY_LICENSES.md`.

## Supervised synthetic classifier

Successful uploads now automatically run IF, EIF and DIF. See
[automatic analysis and progress](docs/AUTOMATIC_ANALYSIS.md).

See [training, evaluation and CSV scoring](docs/SUPERVISED_CLASSIFIER.md) for the
separate supervised baseline. Its synthetic scores are independent of anomaly
rankings and do not establish real-world fraud.

## Persistent screening worker

CSV uploads save a model request in MongoDB. Start the API and the model worker with the same authenticated `MONGO_URI`, `MONGO_DB` and `MODEL_EXECUTION_MODE=worker`. From the `backend` directory, run this in a separate terminal:

```powershell
.\.venv\Scripts\python.exe -m app.model_worker
```

Development, test and production Compose files include a `model-worker` service. It has no HTTP listener: Mongo job timestamps/leases record active work, and Docker supervises the process. The API image's HTTP healthcheck is intentionally not applied to this worker. A queued job survives restarts; abandoned running jobs fail safely and require an explicit retry. Cancellation stops at the next model checkpoint. ML Control links retain the job ID so progress can be reopened after refreshing.

This worker covers IF, EIF-lite and DIF-lite screening only. Forensic/research/national processing still needs durable dispatch integration. Seven-file synthetic classifier import currently trains synchronously on a persistent local backend. Expensive training actions are disabled on Vercel while remote worker infrastructure is unavailable; no hosted model availability is implied.

### Existing investigation deployments

Existing case revisions remain readable. New installations can use `INVESTIGATION_STORAGE_MODE=blocks` after privileged provisioning adds **find/insert/createIndex/listIndexes only** for `investigation_parts` through `backend/scripts/provision_mongo.py`. Never grant update/remove on case history or evidence blocks. Existing deployments default to compatible inline revisions until this additive migration is applied. The arbitrary 200-child cap is removed; both modes enforce an 8 MB revision/block safety guard. Section responses are paginated, while some internal case commands and financial aggregation still load full case sections.

Current rectification evidence, actual test results, release state and unfinished work: [`docs/FINAL_COMPLETION/FINAL_COMPLETION_REPORT.md`](docs/FINAL_COMPLETION/FINAL_COMPLETION_REPORT.md). These reports distinguish local validation from authenticated hosted validation and preserve failed research outcomes.
