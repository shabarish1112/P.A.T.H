# National expenditure intelligence
Source: ecosystem_financial_transactions joined to actual settled payments, or the published equivalent cash read model. Eligible external payments add cash; refunds, recoveries and reversals reduce it by absolute amount. Internal transfers and failed payments are excluded. All money remains integer paise; display formatting does not alter sums.

GET /api/v1/intelligence/expenditure supplies full-scope totals, bounded source evidence and group rankings. Geography, department, agency, scheme, sector, contractor, project, urban/rural, month and financial-year groupings retain identifiers and source labels. Month and fiscal-year drill-down values normalize into validated filters.

The main executive total and scoped transaction ledger use this service. Evidence pagination uses identifier intersections rather than replacing entity filters. Historical knowledge filters also apply to joined payments. Immutable read-model generations must be rebuilt after privileged source corrections.

