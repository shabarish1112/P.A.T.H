# Running the national demonstration

These commands use the isolated local verification database. Existing deployment environment files and baseline source data remain intact. This local setup uses the container's development administrator credential; configure least-privilege database credentials, TLS, persistent storage and encrypted backups separately for deployment.

## Database and backend â€” repository root, PowerShell

```powershell
docker start path-phase2-mongo
$databasePassword = docker exec path-phase2-mongo printenv MONGO_INITDB_ROOT_PASSWORD
$env:MONGO_URI = "mongodb://simulation:$databasePassword@127.0.0.1:27028/path_government?authSource=admin"
$env:MONGO_DB = 'path_government'
$env:JWT_SECRET = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:CORS_ORIGINS = 'http://127.0.0.1:5178'
$env:PYTHONPATH = (Join-Path (Get-Location) 'backend')
```

For a new personal demonstration account, run once and type the password into its masked prompts. Choose a unique email if an account already exists.

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/create_user.py --email yourname@example.com --role admin
```

Start the API in the same terminal.

```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 18000
```

## Frontend â€” second terminal

```powershell
cd C:\Users\shaba\Desktop\PATH\frontend
$env:VITE_API_URL = 'http://127.0.0.1:18000'
npm run dev -- --host 127.0.0.1 --port 5178
```

Open http://127.0.0.1:5178 and sign in. The administrator's Active dataset selector switches between prepared datasets. National ID is 39030076-9e22-4f97-9d16-ff4b0f186be1. Preserved baseline ID is cb84a287-fcb9-41c7-acda-c9e274204484. Selection is audited and analytics cache entries are invalidated.

## Migration and validation â€” configured backend environment

Output directories must be new. Do not overwrite the preserved source.

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/government_dataset.py migrate --source .local/government-phase2-requested --directory .local/government-national-new
.\backend\.venv\Scripts\python.exe backend/scripts/government_dataset.py validate --directory .local/government-national-new
.\backend\.venv\Scripts\python.exe backend/scripts/government_dataset.py import --directory .local/government-national-new
```

Import validates, stages records, builds the legacy read model and activates only after count reconciliation. Failed imports remain isolated. There is no destructive reset in these commands.

## Checks

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend/tests --no-cov -q
cd frontend
npm test -- --run
npm run lint
npm run build
$env:E2E_BASE_URL = 'http://127.0.0.1:5178'
$env:E2E_BROWSER_CHANNEL = 'msedge'
# Set E2E_EMAIL and E2E_PASSWORD privately for a test administrator.
npx playwright test e2e/national.spec.js --workers=1 --retries=0
```

The national browser test requires the prepared baseline and national versions. It switches datasets back and forth and creates a synthetic analyst test account. It must run against a demonstration environment.


## Optional fresh baseline generation

The preserved baseline already exists. To generate a separate baseline without overwriting it:

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/government_dataset.py generate --config data/government-config/requested.json --directory .local/government-baseline-new
```

Use that new directory as --source for migration if desired.

## Explicit activation or rollback through the API

The administrator UI selector is the normal entry point. For PowerShell 7, obtain a token privately and choose a prepared dataset:

```powershell
$login = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:18000/api/auth/login -Body @{ username='yourname@example.com'; password=(Read-Host 'Password' -MaskInput) }
$headers = @{ Authorization = 'Bearer ' + $login.access_token }
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:18000/api/v1/ecosystem/selection/39030076-9e22-4f97-9d16-ff4b0f186be1 -Headers $headers
```

For rollback, replace the final dataset ID with cb84a287-fcb9-41c7-acda-c9e274204484. Both versions remain stored.


## Additive lifecycle/compliance/document enrichment

With the database/backend environment above configured, run from the repository root:

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/government_dataset.py enrich --dataset-id 39030076-9e22-4f97-9d16-ff4b0f186be1
```

This migration has already been published locally. Rerunning returns its stored result and does not duplicate the seed. It preserves original national and baseline collections. New records remain hidden until validation completes. A failed job can be retried after its lease is released/expired; checksum disagreement requires a new named migration, not overwriting old records. Switching active dataset rolls the view back without deleting enrichment.

Open `/compliance`, `/documents` and the contractor profile's Historical business state and comparison panel. Analysts can read public evidence. Reviewers/admins can create cases/documents; assigned-reviewer and sensitive-transition rules remain enforced by the backend.

## Complete verification commands

```powershell
cd C:\Users\shaba\Desktop\PATH\backend
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\mypy.exe app
.\.venv\Scripts\python.exe -m pytest
cd ..\frontend
npm run lint
npm run build
npm test -- --run
$env:E2E_BASE_URL = 'http://127.0.0.1:5178'
$env:E2E_BROWSER_CHANNEL = 'msedge'
# Set E2E_EMAIL and E2E_PASSWORD privately for a demonstration administrator.
npx playwright test e2e/national.spec.js e2e/closure.spec.js --workers=1 --retries=0
```

The browser tests create synthetic test accounts and case revisions and temporarily switch active datasets. Use only a demonstration database. They are not production smoke tests. The isolated verification processes and temporary administrator used during development are cleaned up separately; run the API/UI commands above to start your own session.

## Level 3 financial workspace

After starting the API/UI with the existing configured demonstration database, open /intelligence/expenditure. Select a financial year and geography, then use Open equivalent scoped ledger or another financial module. Source links open stored records; Document chain follows actual references. Reviewer/admin accounts may prepare draft synthetic summaries, publish exceptions or record research assessments. Analyst accounts cannot export protected feature snapshots.

Financial read models are built only with a dedicated maintenance identity. From backend with MONGO_URI/MONGO_DB privately configured: .\.venv\Scripts\python.exe scripts/prepare_intelligence.py. Add --rebuild only after authorized source corrections. This creates derived projections, not new source transactions. Do not grant these maintenance writes to the runtime application role.

Verification from frontend: npx playwright test e2e/intelligence.spec.js --workers=1 --retries=0 (set E2E_EMAIL/E2E_PASSWORD privately, E2E_BASE_URL and E2E_BROWSER_CHANNEL as above). Point-in-time compatibility from project root with PYTHONPATH set to backend: .\backend\.venv\Scripts\python.exe backend/scripts/verify_feature_store.py. This stores additive V2 snapshots; finite scores are not held-out accuracy.

Encrypted recovery uses scripts/encrypted-backup.ps1 with explicit InputFile, OutputFile and KeyFile and Mode Encrypt/Decrypt. Keep production keys outside the backup location. The local isolated recovery database is retained for inspection; it is not the application's active database. Rebuild read models after a production restore using maintenance credentials.

## Level 4 forensic research startup

Keep the original Docker national database; do not regenerate it. Start Docker Desktop and run `docker start path-phase2-mongo`. In a backend terminal, configure private MONGO_URI for the provisioned application identity, MONGO_DB=path_government, JWT_SECRET (at least 32 random characters), CORS_ORIGINS=http://127.0.0.1:5178 and optional FORENSIC_EVALUATION_MONGO_URI for the separate read-only evaluator. Then run:

```powershell
cd C:\Users\shaba\Desktop\PATH\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 18000
```

In a separate terminal:

```powershell
cd C:\Users\shaba\Desktop\PATH\frontend
$env:VITE_API_URL='http://127.0.0.1:18000'
npm run dev -- --host 127.0.0.1 --port 5178
```

Open /forensics/lab from the ML Control Center. Choose a grain and chronological boundaries, submit a small job, inspect actual job stages/model registry, evaluate protected labels if configured, and use research activation/inference. /forensics/alerts lists persisted observations and immutable human decisions; /forensics/graph reconstructs stored evidence.

Reproducible integrated feature/train/evaluate/infer command (set PATH_RESEARCH_EMAIL and PATH_RESEARCH_PASSWORD privately first):

```powershell
cd C:\Users\shaba\Desktop\PATH
.\backend\.venv\Scripts\python.exe backend/scripts/forensic_benchmark.py --rows 900 --trees 32 --evaluate
.\backend\.venv\Scripts\python.exe backend/scripts/forensic_benchmark.py --rows 30 --trees 8 --grain contractors
```

The script performs each stage through authenticated APIs; it is not a disconnected notebook. Results are written under ignored .local. Omit --evaluate when no evaluator is configured. Other grains have no compatible protected labels. Maintenance provisioning uses provision_database and provision_evaluator from backend/scripts/provision_mongo.py under a privileged bootstrap session; never give root privileges to the application. New JSON artifacts and MongoDB records must be backed up together.

Verification: backend `python -m pytest`; frontend `npm test`, `npm run lint`, `npm run build`; actual browser `npx playwright test e2e/forensics.spec.js --workers=1 --retries=0` with private E2E credentials, local base URL and msedge channel. Browser tests append synthetic decisions/models and temporarily switch ready datasets, restoring the original selection.


## Level 4.1 diagnostics and frozen experiment

Open `/forensics/lab` as administrator, then **Detection diagnostics and locked research**. Inspect original label survival, feature quality, the 25 stored validation experiments, validation-only capacity simulator and locked final errors/gates. Expand a model's false-negative list and open its controlled evidence, contractor and project context. Ordinary readers cannot access protected diagnostics. The runtime connection cannot read construction labels.

The existing benchmark `path-research-benchmark-v1` is consumed. Its run button is disabled; repeated experiment POSTs return 409. This is intentional. Do not reset its state, regenerate it or use final results to choose another configuration. A new research version requires a preregistered protocol and independently sealed holdout.

For a clean research environment only, the maintenance operator can run `backend/scripts/build_research_benchmark.py` with privately configured `PATH_RESEARCH_BUILDER_URI`, `MONGO_DB` and `PYTHONPATH=backend`. It stages separate research collections and preserves source data. Run the experiment once through the admin laboratory. Supply `FORENSIC_EVALUATION_MONGO_URI` only to the protected evaluator path and provision the least-privilege roles first. Do not give the runtime a root/builder URI. The baseline lacks recorded-at dates; construction uses the documented published national counterpart's pre-2017 context.

`backend/scripts/export_research_reports.py` regenerates aggregate documentation from the ignored measured artifacts, not models or labels. Existing private artifacts are required. Do not publish `.local` or test credentials. Full original 200,000-row training was not performed: about 0.8 GiB free RAM was observed, and adequate bounded-memory execution remains outstanding.

Verification from the repository: `cd backend; .\.venv\Scripts\python.exe -m pytest`, `python -m mypy app`, `python -m ruff check .`; frontend: `npm test`, `npm run lint`, `npm run build`. Real browser check: `npx playwright test e2e/research.spec.js --workers=1 --retries=0`, with private E2E_EMAIL/E2E_PASSWORD, E2E_BASE_URL=http://127.0.0.1:5178 and E2E_BROWSER_CHANNEL=msedge. The test restores the national dataset after checking baseline isolation. Training was executed through authenticated API/background jobs before browser verification; the browser does not rerun the consumed holdout.

## Level 4.2 / Level 5 continuation — 2026-11-30

The preceding Level 4.1 full-population limitation is superseded by the measured Level 4.2 execution: all 200,000 national transactions were processed and independently scored by IF/EIF/DIF. Results and timing are in FULL_NATIONAL_EXECUTION_REPORT.md. This does not establish national detection accuracy or model promotion.

Use the existing setup/start scripts and private environment configuration. The observed local verification services were frontend `http://127.0.0.1:5178` and API `http://127.0.0.1:18000`; normal configured ports may differ. An authorized database operator runs `provision_database` and `investigations.initialize` to establish additive collection privileges/indexes; do not run APIs with the bootstrap identity.

Open Case Command Center (`/investigations`). An administrator grants dataset-scoped specialties through the registry; then create an evidence-backed referral, assign a senior investigator and different director, and follow the supported lifecycle. Research quality remains separate from financial decisions. Reports can be printed to PDF. Do not rerun a consumed confirmation benchmark.

For an unprocessed dataset only, configure authenticated runtime `MONGO_URI`, `MONGO_DB`, `JWT_SECRET` and `PYTHONPATH=backend` privately, then use `backend/.venv/Scripts/python.exe backend/scripts/national_detection.py` and `backend/.venv/Scripts/python.exe backend/scripts/national_ml.py`. These are local/worker jobs; a completed immutable pass refuses duplicate execution. The current CLI cutoff is fixed to the documented 2026-11-26 snapshot; update/version deliberately for another research date. Do not launch full national jobs on request-limited serverless infrastructure.

The dedicated E2E test requires private local fixture/account JSON under `.local`, as documented in the test; these verification-only artifacts are not published. Other unit tests run without that fixture. No cloud seed or root credentials are bundled.
