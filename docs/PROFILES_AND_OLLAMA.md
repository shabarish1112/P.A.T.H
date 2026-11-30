# Vendor/agency profiles and guided investigation assistant

## What is implemented

Open **Profiles** in the navigation, choose Vendors or Agencies, then select a name. The profile shows all matching payments in the active upload: count, total, average, recorded date range, monthly history, recent payments, saved alerts and selected-alert rate. Transaction investigations link back to vendor and agency profiles.

Counts and totals include every matching transaction, not only the selected alerts. The selected-alert rate is saved Top-K alerts divided by all payments in that profile. It is not a fraud rate or a calibrated risk probability. Before analysis, the rate is unavailable rather than reported as zero.

Profiles currently group exact vendor/agency names within each dataset. Their IDs include the dataset ID, so a new upload cannot accidentally inherit the old profile. Consistent source identifiers are needed before combining entities across datasets; similar names alone are insufficient.

History displays the latest 24 recorded months, recent payments the latest 10 transactions, and alerts the first 20 by existing model rank. Names support literal search and cursor pagination. Existing database collections and permissions are reused; no migration is required.

The investigation assistant provides three guided actions: explain key evidence, explain payment history and suggest checks. It works on both transactions and profiles. It is a guided evidence assistant, not unrestricted chat, document ingestion or a trained fraud classifier.

## Ollama integration

Ollama is optional and off by default. When enabled, the backend sends a bounded evidence catalog to the configured server's `POST /api/chat`, using a JSON response schema and temperature zero. The model selects evidence IDs and check IDs; it does not write the displayed financial claims. The server validates all selected IDs and renders the original facts and amounts. Unknown IDs, additional claims, malformed output, network failures and timeouts fall back to deterministic guidance. Model output cannot change scores, priorities, transactions or reviews.

Dataset/run identity is checked again after inference to reject stale answers. Requests require an authenticated analyst, reviewer or admin. Responses use `private, no-store`. Raw account secrets and reviewer identities are not sent to Ollama. Names and uploaded values are treated as untrusted data; the assistant has no tool-execution capability. The transport follows no redirects, uses no proxy environment settings, limits response size and allows only two simultaneous model calls per worker. Only trusted administrators should configure its server origin.

The fallback is clearly labeled. It does not pretend a model was called. Without Ollama, profiles, transaction evidence, review decisions and the evidence guide continue to work.

Official API references: [chat](https://docs.ollama.com/api/chat) and [structured output](https://docs.ollama.com/capabilities/structured-outputs). This integration targets a local/self-hosted server supporting structured output; it does not configure the Ollama cloud service.

## Local installation verified on 10 November 2026

This computer now uses the official **Ollama 0.40.16 CPU runtime** in `.local/ollama/`, with **qwen2.5:1.5b** stored in `.local/ollama-models/`. Only CPU components were downloaded from the official standalone release. Archive entry checks passed and Windows verified the Ollama executable's publisher signature. No global Ollama installation or cloud account is needed for this project-local setup.

`backend/.env` is configured with Ollama enabled, the loopback origin `http://127.0.0.1:11434`, model `qwen2.5:1.5b` and a 60-second timeout. Database credentials were preserved. Both the private configuration and runtime/model folders remain excluded from Git.

Start P.A.T.H. normally; its launcher now starts the project-local Ollama service when enabled. The service binds only to 127.0.0.1 and runs one model request at a time to suit this computer's 8 GB RAM. To inspect the installation from the project folder:

```powershell
.\ollama_local.bat list
.\ollama_local.bat ps
```

Real local-model calls succeeded for vendor, agency and transaction evidence: approximately 14.1, 13.0 and 12.3 seconds respectively. Each returned `mode=ollama` with six validated evidence references. Loaded model memory was about 1.1 GB, using CPU rather than GPU. The backend was restarted and its readiness check passed. All 98 backend tests also passed after installation; automated tests explicitly keep live Ollama disabled unless using controlled transport responses.

The first request after the model unloads can take longer. Deterministic fallback remains available for provider errors. The model is used for guided investigation evidence selection, not trained fraud prediction.

## Local setup on another computer

The project is in `C:\Users\shaba\Desktop\PATH`. Its backend virtual environment, frontend dependencies, environment file, users and datasets were present during this update. Start it normally:

```powershell
cd C:\Users\shaba\Desktop\PATH
.\start_path.bat
```

Open <http://localhost:5173/profiles/vendors> and sign in using an existing P.A.T.H. account. Switching to Agencies is available on that page. No new application account is needed for this upgrade.

To enable local model assistance:

1. Install [Ollama for Windows](https://ollama.com/download/windows).
2. Open a fresh terminal. Download a small model supporting structured JSON output, for example:

   ```powershell
   ollama pull qwen2.5:1.5b
   ollama list
   ```

3. Ensure Ollama is running. Its desktop app normally runs the server; if it is not running, use `ollama serve` in a separate terminal.
4. Add or edit only these settings in `backend/.env`, preserving database credentials and JWT configuration:

   ```dotenv
   OLLAMA_ENABLED=true
   OLLAMA_BASE_URL=http://127.0.0.1:11434
   OLLAMA_MODEL=qwen2.5:1.5b
   OLLAMA_TIMEOUT_SECONDS=60
   ```

5. Restart the FastAPI backend after changing settings, then refresh the browser. If running the API in a terminal, stop it with Ctrl+C and restart with `start_backend.bat`. The normal launcher reuses an already-running backend; running the launcher twice does not reload its environment. If your API was started in the background, stop only that project's API process before relaunching; avoid stopping unrelated Python programs or active model jobs.
6. Click an assistant action. A successful inference shows **Ollama-assisted evidence selection**. Otherwise the notice explains that verified fallback guidance is being shown.

Hardware controls speed. A cold model may exceed the timeout; warm it locally or choose a smaller compatible model. This update does not automatically download model weights, install global applications or enable an external provider. A hosted backend needs a securely reachable Ollama server: `127.0.0.1` on a hosted backend refers to that server, not your Windows laptop. Do not expose Ollama's unauthenticated port directly to the internet.

## API additions

All routes require existing read-role authorization:

- `GET /api/profiles/vendors` and `/agencies`: `q`, `cursor`, `limit` (1–100).
- `GET /api/profiles/vendors/detail?name=...` and `/agencies/detail?name=...`.
- `POST /api/assistant/explain`: `dataset_id`, `scope` (`transaction`, `vendors`, `agencies`), `name`, and optional `focus` (`overview`, `history`, `checks`).

An answer includes its dataset ID, actual mode (`ollama` or `deterministic`), a notice, source-labeled facts and suggested checks. A changed dataset/run produces HTTP 409 with a refresh instruction. No endpoint accepts a caller-selected model server URL or arbitrary prompt.

## Verification and limits

- Backend: 98 tests passed; coverage 91.23%. Tests include actual HTTP payload construction, valid and invalid model replies, timeout fallback, access controls, literal searches, pagination, totals and dataset/run isolation.
- Frontend: 31 tests passed; line coverage 93.42%, branch coverage 81.40%. Tests include profile navigation, payment links, fallback guidance and stale-dataset errors.
- Ruff lint/format, mypy (71 source files), frontend lint and production build passed.
- Read-only checks against the local MongoDB data returned profiles, monthly totals and assistant answers for both entity types and transactions.
- Edge checks passed for both entity types in light/dark at 1440, 1024 and 390 pixels, with no console errors or page overflow. They used read-only server-generated responses through browser interception; live reviews were not changed. Repeatable local checks and screenshots are in `.local/upgrade-browser*`.
- Initial upgrade tests used controlled Ollama responses. Live model inference has now also passed for all three assistant scopes; see the installation record above.
- Model training/scoring/ranking were unchanged. Verified fraud-outcome labels, time-safe predictive features, held-out evaluation and calibration are still prerequisites for supervised fraud prediction. Existing review flags and synthetic labels must not be relabeled automatically as confirmed fraud.
- Existing user edits in root `.env.example`, `data/public_fund_demo.csv` and `backend/scripts/setup_admin.py` were preserved. Changes are local and uncommitted; nothing was pushed or deployed.

## Verification commands

From `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m ruff format --check app tests
.\.venv\Scripts\python.exe -m mypy app
.\.venv\Scripts\python.exe scripts/export_openapi.py
```

From `frontend`:

```powershell
npm run lint
.\node_modules\.bin\vitest.cmd run --coverage --maxWorkers=1
npm run build
```

From the project root: `node .local/upgrade-browser.cjs` (uses installed Edge and local read-only QA responses).
