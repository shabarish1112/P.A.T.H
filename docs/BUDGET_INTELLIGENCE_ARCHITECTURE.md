# Budget intelligence architecture
Budget analysis separates recorded allocations, internal fund releases, approved contract awards, certified work and settled external cash. Award value is not an active commitment balance or recognized contractor revenue. Released less paid is a scoped arithmetic difference, not independently verified treasury cash.

Source collections are ecosystem_budget_allocations, ecosystem_fund_releases, ecosystem_contracts, ecosystem_measurement_entries and the canonical external cash pipeline. Ratios require present, positive denominators. Missing original/revised appropriation taxonomy and reappropriation history remain unavailable.

Filters resolve project and contractor cohorts before source aggregation. Evidence links preserve real source identifiers. Cash-specific payment-status and transaction-type filters are rejected on budget modules rather than silently applying incompatible definitions.

