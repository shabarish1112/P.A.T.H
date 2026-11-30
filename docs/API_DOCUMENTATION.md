# Ecosystem API documentation

All routes require an authenticated analyst, reviewer or administrator. Prefix /api/v1/ecosystem.

GET /quality returns the active dataset manifest and implemented validation report.

GET /{kind} returns items and next_cursor. Supported parameters include q, after, limit (1–100), as_of (ISO date), contractor_id, agency_id, project_id, contract_id, invoice_id and tender_id.

GET /{kind}/{id} returns a canonical record, optionally filtered by as_of. Missing datasets, kinds or records return 404.

Kinds: contractors, agencies, projects, tenders, contracts, invoices, transactions, measurements, inspections, persons, schemes, budgets, funds, credentials, financials, ownership, bids, payments and timeline.

Protected anomaly_ground_truth has no registry endpoint. Dataset write operations are currently operator CLI operations, not public HTTP endpoints. The complete application OpenAPI schema includes the new routes under the existing documentation configuration.
