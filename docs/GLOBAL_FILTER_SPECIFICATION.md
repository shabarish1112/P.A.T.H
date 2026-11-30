# Filter contract and remaining integration

Existing ecosystem lists support bounded ID cursor, search, FY (April-March), effective/known dates, custom date bounds, contractor/project/agency/department/contract/tender/invoice/payment/state/district references. Profile summaries support FY and effective/known dates. National dashboard supports expenditure state and historical/FY parameters. Government list/profile contexts persist through URL query parameters.

New governance lists support effective/known date, contractor/project/agency, status, title search and ID cursor. Case/document details support historical dates; documents support revision selection. Lifecycle comparison persists compare_to in the URL. These are scoped contracts, not a completed universal global filter architecture.

Outstanding: one shared validated global model; calendar year/quarter/month; city/village/urban-rural, government level, sector, scheme and procurement/status filters across all relevant modules; cascading geography; permission/dataset-aware option APIs; consistent retained navigation context; individual chips/reset; export consistency; explicit rejection/applicability notices for unsupported parameters. Department scope is not yet supported by governance lists. Do not assume arbitrary URL parameters are applied merely because they remain visible.

No claim is made that all filters apply to existing ML charts, ledger, search or compliance statistics. This requirement remains incomplete.


Status: Level 2 remains partially complete. See LEVEL_2_COMPLETION_REPORT.md for outstanding acceptance criteria.
