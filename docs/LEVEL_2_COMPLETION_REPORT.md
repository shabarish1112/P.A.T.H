# Level 2 closure assessment

## Level 3 dependency follow-up, 27 November 2026

Shared financial filters now connect financial modules, the scoped ledger and profile money totals. Source chains follow stored transaction/payment/invoice/measurement/contract/tender/project references. Authorized preparation registers draft synthetic source summaries idempotently; these are not independent signed approvals. Historical known-date filtering remains enforced. Broader nonfinancial registries expose scope limitations rather than claiming universal analytical filtering. Original Level 2 limitations below remain unless explicitly superseded here.

**Level 2 partially complete, with specific outstanding acceptance criteria.** This increment implements real lifecycle enrichment, historical comparison, role-controlled append-only cases and document workflows. It does not satisfy the entire final-closure brief. Official geographic reference completeness and production certification are separate, unverified milestones.

## Dataset preservation and actual additions

| Measure | Stored/published result |
|---|---:|
| Original canonical source records before and after | 939,116 |
| Published additive records | 80,500 |
| Source plus published seed | 1,019,616 |
| Lifecycle event records | 19,700 |
| Historical business-state versions | 35,700 |
| Additional synthetic persons | 1,000 |
| Annual/interim source statements | 16,000 (15,000 annual + 1,000 interim) |
| Historical compliance versions, included in business-state versions | 5,200 |
| Seed audit observations | 100 |
| Seed document revisions | 24,000 |
| Seed document categories | 9 |
| API-supported document categories | 50 |
| National source/master ledger rows, each | 200,000 |
| National source/master payment sum, each | 75,605,873,439 paise |

Browser-created case revisions are additional to the immutable seed count. The final raw `.local/closure-counts.json` records the actual operational revision total. The 56,400 lifecycle collection rows comprise events, business-state versions and persons; do not count those categories twice.

The active national ID remains `39030076-9e22-4f97-9d16-ff4b0f186be1`; baseline `cb84a287-fcb9-41c7-acda-c9e274204484` remains stored, has 200,000 source transactions and is protected from legacy deletion/retention. No source regeneration, ML retraining or production deployment occurred.

## Requirement-to-implementation matrix

| Requirement | Existing / added implementation | Missing functionality | Collections | API | Frontend | Migration | Tests / evidence | Acceptance |
|---|---|---|---|---|---|---|---|---|
| Preserve national ecosystem | Original manifest counts rechecked after additive job | None for count preservation | Original ecosystem_* | Existing selection | Dataset selector | Additive only | closure-after-inventory.json; national browser rollback | Verified |
| Business lifecycle | Ten illustrative trajectories; identity, ownership, registration, address, operations, capability, equipment, finance | Full mergers/JVs/subcontract/director-role catalogue | ecosystem_lifecycle_records | governance/contractors/{id}/lifecycle; ecosystem/lifecycle | Contractor state/comparison panel | level2-closure-v1 | test_governance.py; closure browser | Partial |
| Historical semantics | Effective/knowledge snapshots, previous versions, half-open source intervals | Comprehensive retroactive entity corrections and supersession metadata | lifecycle_records; case/document versions | as_of, known_as_of, compare_to | Date controls and comparison | Published versions | Known-before-successor regression, ownership/closure tests | Partial |
| Financial continuity | Existing annual/interim statements preserved; source-linked capacity snapshots | All requested loan/guarantee/payable/gross-profit fields and revisions | contractor_financials; lifecycle_records | Existing financials + lifecycle | Financial statements tab/comparison | 16,000 snapshots | Source reconciliation; additive test | Partial |
| Timeline | Canonical procurement/payment events plus lifecycle events and statements | Full event taxonomy/category/calendar filters | contractor_events; lifecycle_records; existing sources | ecosystem/timeline | Existing timeline with source links | Existing source + enriched events | Timeline tests; national browser | Partial |
| Eligibility consequences | Inactive/expired registration changes eligibility view; rejects later awards at publication | Universal new-award policy enforcement | lifecycle_records; contracts | lifecycle snapshot | Eligibility reasons | Prepublication validation | Closure/validity tests | Partial |
| Compliance requirements | 5,200 versions for four illustrative categories | All categories and historically scoped jurisdictional policy rules | lifecycle_records | lifecycle read | Snapshot panel | Four category series | Enrichment checks | Partial |
| Cases/legal workflow | Create, assigned reviewer, response/findings, resolution/appeal/reopen, immutable revisions | Structured final decision/corrective action fields; comprehensive legal evidence forms | ecosystem_case_versions | governance/cases and transitions/history | /compliance and details | 100 seed observations | HTTP role/isolation/conflict tests; browser action | Functional core; full brief partial |
| Compliance dashboard | Latest requirement/case counts, effective/known scope, explicit whole-dataset notice | Geographic/department trends, upcoming expiries and complete financial recovery KPIs | lifecycle_records; case_versions | governance/cases/dashboard/summary | Compliance snapshot | No extra dataset | HTTP test and Edge assertion | Partial |
| Document metadata | Canonical references, watermark, checksums, classification, revision metadata | All representative category samples and every required financial chain | ecosystem_document_versions | governance/documents | /documents; profile links | 24,000 seeded docs | Hash/access/version tests | Functional core; integration partial |
| Document workflows | Create, submit/verify/reject, corrected draft, replacement status, archive, preview/download, history | Automatic expiry, dedicated metadata access logging, complete UI evidence linking | document_versions; audit_logs | transitions/history/content/preview | Revision links and download | Append-only | Browser watermark/download; immutable correction tests | Partial |
| Universal filtering | Existing scoped APIs and URL history; new governance scopes | Canonical global model, all filters, cascades/options/chips, consistent search/export | Existing sources | Scoped routes only | Existing controls | None completed | GLOBAL_FILTER_SPECIFICATION.md | Incomplete |
| Financial consistency | Source/master totals equal; profiles retain existing source aggregations | Identical full-filter aggregates/export; all reversal/transfer/status semantics | Source/master ledgers | Existing analytics/profile routes | Existing dashboard/ledger | No financial writes | Matching paise totals; national browser | Partial |
| Authentication/isolation | Existing protections plus writer/assigned-role/document checks | Deployment-specific authorization and least-privilege certification | users/audit/versions | All new routes authenticated | Read-only analyst controls | Unique revision indexes | HTTP denial/isolation/conflict tests | Local controls verified |
| Operational hardening | Scoped deterministic job, lease, hidden failed stages, checksum-safe retry | TLS, encrypted backup restore drill, monitoring and real concurrency/load certification | jobs/locks | Existing health | Existing error states | Idempotent enrichment | Failure/retry tests | Deployment readiness unverified |
| Performance | Measured pre/post endpoint first/warm median/p95 and error rate | True cold-cache, load tests and new explain-plan capture | Source and new read indexes | Ten measured paths | Existing screens | Compound indexes | PERFORMANCE_BENCHMARKS.md | Local evidence only |
| Browser A-H | Original national composite plus new ownership/case/doc composite | Full response-to-resolution browser path, all document revisions/permissions and universal-filter E/F workflow | Actual MongoDB | Real services | Installed Edge | Actual seed | BROWSER_VERIFICATION_REPORT.md | Partial coverage of full A-H |

## Verification

Final full backend run: **144 passed**, **91.72% coverage** (85% gate). Final full frontend run: **50 passed**, statements 90.40%, branches 82.08%, functions 92.59%, lines 91.81%, all configured gates passed. Strict mypy passed **88 source files**. Ruff check and format check passed **128 Python files**. Frontend lint and production build passed. Following sidebar/style-only integration, seven focused navigation/governance/comparison tests also passed; the scope-form reset adjustment received an additional targeted check. OpenAPI was regenerated. No coverage threshold, timeout or security control was lowered to obtain a pass. Existing test cases were preserved; one profile fixture gained the new lifecycle API response.

## Remaining acceptance criteria

Complete universal filters and matching financial exports; complete lifecycle/agency/project/amendment version types and policy enforcement; complete jurisdiction-sensitive compliance categories/KPIs; connect every required document chain and metadata access log; complete financial fields; execute every browser substep; verify least-privilege runtime/backup restoration and deployment-specific controls. These implementation gaps are not caused by missing official geographic exports.

Exact setup, migration and verification commands: RUN_NATIONAL_DEMO.md. Detailed implementation/limits: CONTRACTOR_LIFECYCLE_REPORT.md, HISTORICAL_VERSIONING_REPORT.md, COMPLIANCE_WORKFLOW_GUIDE.md, DOCUMENT_INTELLIGENCE_GUIDE.md, GLOBAL_FILTER_SPECIFICATION.md, FINANCIAL_RECONCILIATION_REPORT.md and PRODUCTION_HARDENING_REPORT.md.

## Final stored snapshot

Actual source plus additive records: **1,019,625**. Document revisions: **24,000**. Case revisions: **109** across **103** cases. This includes browser-created observations/revisions; it does not change the 80,500-record immutable seed. Readiness endpoint returned `ready`. Final national browser test passed in 11.5s; the repaired, repeatable closure scenario passed in 9.7s (12.8s runner).
