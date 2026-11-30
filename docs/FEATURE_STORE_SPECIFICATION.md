# Point-in-time feature store

## Level 4 forensic extension

The legacy point-in-time-v2 store remains unchanged. The new forensic-pit-v1 store uses separate schemas for transactions, invoices, contracts, contractors, projects, agencies and relationships; see FEATURE_DICTIONARY.md. It records immutable content-derived identity, dataset/version, observation/knowledge cutoff, calculation version/time, missingness, context and source lineage. The representative national extraction produced 900 transaction snapshots; six other grain checks produced 30 each, with overlapping smoke snapshots reused idempotently.

The training pipeline fits imputation/scaling only on the training partition and stores them in a checksummed JSON artifact. Future settlement, source dates and same-day histories are explicitly excluded. This is not the complete proposed peer/seasonal feature catalogue.
Version point-in-time-v2 records dataset, entity, observation date, knowledge cutoff, source lineage, feature values, missingness and a deterministic identity. Repeated identical requests reuse the snapshot.

Transaction features: log absolute payment amount; ratio to the vendor's preceding outgoing-payment mean; and preceding settled outgoing-payment counts over 7, 30, 90 and 365 days. Returns do not inflate vendor outgoing frequency. Contractor, project and agency snapshots offer limited cash/count context; the full proposed entity catalogue remains incomplete.

Only explicit allowlisted fields enter model_matrix. Missing features reject the matrix rather than becoming zero. GET/POST /api/v1/intelligence/features and GET /features/export require reviewer/admin roles. Actual verification generated 20 V2 snapshots with a 14/6 chronological split. Earlier development V1 snapshots are excluded by version selection.

