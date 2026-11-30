# Analytical API
Prefix /api/v1/intelligence. Authentication is required; shared FinancialFilters reject unknown/invalid parameters.

Read routes: /metrics, /options, /evidence/{kind}, /{module}, /{module}/export and /{module}/report. Modules: executive, expenditure, budgets, fund-flow, contractors, procurement, project-performance, payments, reconciliation, relationships, risk, data-quality. Exports contain full-scope summary plus bounded current-page evidence. Printable reports are escaped standalone HTML, suitable for browser printing to PDF.

Source chain: GET /document-chain/{transaction_id}; POST /document-chain/{transaction_id}/prepare requires reviewer/admin and registers draft synthetic summaries only.

Reviewer/admin: POST /features, GET /features, GET /features/export, POST /reconciliation/scan, POST /reconciliation/{id}/review and POST /risk/assess. Admin only: POST /risk/rules. Revision conflicts return 409. Incompatible filter semantics return 422. Cross-active-dataset scopes return 409. Missing source evidence is not fabricated.

