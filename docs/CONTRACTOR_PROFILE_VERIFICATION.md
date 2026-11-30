# Contractor profile verification

Canonical routes /contractors/:identity, /agencies/:identity, /departments/:identity and /projects/:identity retrieve historical summaries and lazily paginated source sections. Existing generic tender, bid, contract, invoice, payment, allocation, measurement and geography routes remain canonical record views.

Metrics aggregate contract awards, certified measurements, net invoice dues and actual payments separately. Financial statements distinguish certified-invoice accrual revenue, private simulated revenue and cash collections, with carried equity and receivables. Withholding is expensed under an explicit simulation assumption. This is not a claim of compliance with a particular accounting standard.

Historical contractor identity is reconstructed from effective/recorded versions. Before 2019 the first state version is returned; later scope selects the applicable version. Ownership, credentials, statements and procurement sections apply the same effective/knowledge cutoff. Complete historical organization and all business-event variation are not yet simulated.

The timeline composes persisted establishment, credential, bidding, contract, invoice, payment and inspection facts with bounded per-source reads and a stable keyset cursor. No ground-truth labels enter it.

The browser verified credentials, annual statements, a 2018 historical profile, source financial links, project and agency profiles, global search, baseline rollback and protected access. Rich compliance/dispute histories, document previews, director changes, joint ventures and a relationship graph remain pending. Empty source sections explicitly report missing supporting records.
