# Remediation roadmap

Use isolated staging and review each change separately. Keep the existing dark visual system and working CSV/ZIP flows. No remediation was applied during this audit.

| Priority | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| P0 / Critical | 0 | 0 | 0 | 0 |
| P1 / High | 5 | 0 | 1 | 6 |
| P2 / Medium | 16 | 2 | 0 | 18 |
| P3 / Low | 2 | 0 | 0 | 2 |

| Step | Work | Depends on | Exit evidence |
|---|---|---|---|
| 1 | Validate review membership (AUD-001), then make review/audit writes atomic or recoverable (AUD-002). | None; agree on event durability policy. | Missing payments never persist. Injected audit failure produces no misleading committed outcome. |
| 2 | Define retention, deletion, and historical access (AUD-003, AUD-010). | Step 1 and record-retention policy. | No orphan operational records; authorized retained history remains accessible. |
| 3 | Repair committed E2E and formatting (AUD-004, AUD-025), and update the dev advisory gate (AUD-017). | Can begin in parallel with Steps 1–2. | Clean checkout passes the current upload/review flows and dependency gates. |
| 4 | Add restart-safe job dispatch and retry (AUD-005). | Step 1 persistence decisions. | Stop/restart workers during model execution; no duplicate or cross-dataset results. |
| 5 | Correct metric semantics and priority (AUD-007, AUD-020, AUD-021, AUD-026); improve explorer pagination (AUD-009). | Agreement on metric definition, stable run identity. | Review counts, threshold counts, and comparison scope are independently testable. |
| 6 | Fix scroll discoverability, chart and row access, and lifecycle controls (AUD-008, AUD-011–014). | API work where required. | Repeat six-width checks, axe, keyboard and manual screen-reader workflows. |
| 7 | Align provisioning and logout policy (AUD-015–016); validate money bounds (AUD-019), telemetry (AUD-022), and resource budgets (AUD-018). | Policy decisions; Step 1 for audit behavior. | First-login, session, validation and fault-injection tests pass. |
| 8 | Measure query and bundle costs before tuning (AUD-023–024). | Stable staging dataset and monitoring. | Comparable p95, execution plans, and cold-load measurements. |
| 9 | Verify production-like Docker/TLS, image scanning, backup and restore (AUD-006). | Steps 1–4 and a working isolated Docker engine. | Signed-off staging rehearsal, restore evidence, explicit rollback and owner approval. |

Do not remove retained evidence during schema or lifecycle migration without an approved policy and tested restoration. No numerical readiness score is used; the gates above are evidence-based.
