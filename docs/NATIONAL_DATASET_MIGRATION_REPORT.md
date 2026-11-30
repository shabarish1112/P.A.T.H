# National dataset migration report

Active national dataset: `39030076-9e22-4f97-9d16-ff4b0f186be1`.
Preserved baseline: `cb84a287-fcb9-41c7-acda-c9e274204484`.

The national version contains 939,116 canonical records and an additional 200,000-row legacy transaction read model. The read model is a projection, not additional expenditure. All canonical collection counts were independently reconciled against the manifest in MongoDB.

Representative current geography covers all 36 current states/UTs. References comprise 40 curated country/current/historical jurisdiction records and 2,340 synthetic places. There are 351 synthetic district records, 585 city records and 1,404 rural records, including historical-jurisdiction fixtures. The 36 current jurisdictions alone have 324 districts, 540 cities and 1,296 rural places. These are explicitly synthetic locations, not official administrative coverage.

Organizations comprise 216 synthetic departments and 500 executing agencies. The dataset retains 1,000 contractors, 5,000 projects, 40,000 bids, 80,000 invoices and 200,000 transactions. It contains 3,000 contractor state versions and 16,000 annual/interim financial statements. Contractor segments are simulation assumptions: 550 local, 300 regional, 120 multi-state and 30 national. Actual project awards span multiple current-state mappings for 450 contractors, including the regional segment.

Project geography determines dependent transaction geography. Agency and department assignments derive from project jurisdiction. Bidder assignments are reselected from contractors with the simulated operational reach; capacity is explicitly raised under a disclosed synthetic qualification assumption. This is not a verified statutory procurement eligibility engine.

Selected administrative reorganizations map historical records to predecessors and current reporting to current_state_id. Synthetic district/city/village fixtures have validity intervals under those jurisdictions. No political boundaries or official LGD codes were invented. Broader real-world boundary and naming histories remain outside this fixture.

The baseline JSONL files were read without modification. Manifest lineage records the source SHA-256, source directory, migration reasons and previous record IDs. Dataset namespaces preserve both baseline and national records. Browser rollback and reactivation passed.

## Actual canonical counts

| Collection | Rows |
|---|---:|
| government_organizations | 716 |
| contractors | 1,000 |
| contractor_versions | 3,000 |
| persons | 1,000 |
| ownership_relationships | 1,000 |
| contractor_credentials | 1,000 |
| contractor_financials | 16,000 |
| government_schemes | 20 |
| projects | 5,000 |
| tenders | 5,000 |
| tender_bids | 40,000 |
| contracts | 5,000 |
| budget_allocations | 5,000 |
| fund_releases | 5,000 |
| measurement_entries | 80,000 |
| project_inspections | 80,000 |
| invoices | 80,000 |
| payments | 200,000 |
| payment_allocations | 200,000 |
| financial_transactions | 200,000 |
| contractor_events | 1,000 |
| documents | 0 |
| anomaly_ground_truth | 1,000 |
| geographic_regions | 2,380 |
| contractor_addresses | 1,000 |
| project_locations | 5,000 |

## Actual location activity

MongoDB distinct/aggregation queries confirmed project activity in 341 synthetic districts, 513 synthetic cities and 1,130 rural places. There are 1,472 urban and 3,528 rural projects. These activity counts are distinct from the larger reference catalog counts above. Organization levels comprise 12 union, 469 state and 235 local records.
