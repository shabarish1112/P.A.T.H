# Government data architecture

Phase 2 records use separate ecosystem_* MongoDB collections, each scoped by dataset_id. Immutable synthetic identifiers join entities within a dataset. Legacy collections and the existing seven-file ML pipeline remain separate. The active ecosystem pointer selects a validated import; it does not activate a legacy anomaly model.

Money is integer paise. Internal fund releases are separate records; final_expenditure ledger records represent external payments. Invoice gross less deductions equals net payable. Multiple partial payment allocations sum exactly to each invoice net value and payment total. The current simulation settles all invoices.

The generator streams JSONL per collection. Validation uses disk-backed SQLite reference lookup and allocation sums. Import batches at 1,000 records and checks collection counts before setting readiness and updating the active pointer. Failed imports remain isolated. Concurrent imports are not yet serialized or resumable.

Dates are ISO calendar dates. as_of filters record availability by effective_from. Full bitemporal reconstruction and changing lifecycle versions are pending. Current contractor histories contain establishment and a single version.

Simulation policies are illustrative assumptions. Agency names, people, contact addresses and identifiers are explicitly synthetic. Sector labels describe 25 categories but their operational templates are currently shared. No official government integration or verified historical policy compliance is claimed.
