# Deployment status — 8 December 2026

The existing public website https://path-lilac.vercel.app is running commit 99a7b454ebd58c34dd0e3bca54badd403354e9b6. Vercel deployment dpl_3dL9LcsU49uxEiqCwYuGkuJS4tjV is READY; its immutable URL is https://pat-fsxik1qth-red-7f6a.vercel.app. GitHub main contains this commit. All five CI jobs passed in run47984707412: backend, frontend, secret scan, Docker build and E2E.

Actual public verification: login/deep SPA routes200; readiness200; protected anomaly/investigation APIs401; Inter font200 and nosniff headers. A real Edge/Playwright deployment test passed7.9s, including mobile overflow, font loading and unauthenticated redirects. This does not establish authenticated hosted workflows: no valid hosted application account was available.

A subsequent scoped frontend timeout fix is being verified locally and is NOT yet deployed. See EXECUTION_STATE.json before assuming source and production match.

Rollback candidate: dpl_8qq2xUBcSDQKeeJ4m6UsgXPJiKjG (baseline1d9ea5c). No production database migration or private dataset/account publication occurred.

Remote staging backend has no verified correct database configuration; production secrets were not copied into preview. Remote persistent worker hosting remains unavailable, and Vercel expensive model-training actions remain disabled. Local API and worker share authenticated Mongo settings and MODEL_EXECUTION_MODE=worker. From backend run .\.venv\Scripts\python.exe -m app.model_worker; Compose also defines model-worker.

Existing cloud investigation storage remains compatible inline by default. A privileged operator must grant append-only find/insert/index access to investigation_parts before enabling INVESTIGATION_STORAGE_MODE=blocks. Never grant runtime update/delete on immutable history or blocks.
