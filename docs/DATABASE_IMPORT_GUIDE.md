# Database import guide

Run from the repository root with backend on PYTHONPATH. Set MONGO_URI, MONGO_DB and JWT_SECRET for the intended isolated database, or run from backend with its environment configuration. Keep credentials out of command history and source control.

```powershell
$env:PYTHONPATH='backend'
.\backend\.venv\Scripts\python.exe backend/scripts/government_dataset.py validate --directory .local/government-phase2-requested
.\backend\.venv\Scripts\python.exe backend/scripts/government_dataset.py import --directory .local/government-phase2-requested
```

The importer creates ecosystem_* collections, indexes and a dataset manifest. It requires database privileges to create and write these collections. It activates only after validation and count reconciliation. It never deletes legacy data. An interrupted or failed import needs operator cleanup or a new import; resumable checkpoints and a UI are pending.

Development data was imported into path_government inside the isolated path-phase2-mongo container on loopback port 27028. Credentials were generated for that container and were not written to the repository. Configure the application for that database deliberately before opening /government/contractors. This is a separate database from the existing running application.

The container currently uses Docker-managed anonymous storage. Establish encrypted, named persistent storage and backup procedures before retaining any deployment data.
