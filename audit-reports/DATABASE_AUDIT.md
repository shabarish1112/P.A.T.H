# Database Audit

Mongo stores transactions, datasets, runs, alerts, review events, jobs, settings, accounts, refresh state, audit logs, master rows, model artifacts and bundle chunks. Source defines scoped grants, unique keys, validators and retention. The audit did not change real records. Mongomock does not validate actual storage engine, transactions, TLS, backup or all aggregation behavior. Resolve lifecycle and commit issues before changing topology.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 2 | 0 | 0 | 2 |
| Medium | 0 | 0 | 0 | 0 |
| Low | 0 | 0 | 0 | 0 |

## AUD-001 — Reviews can reference nonexistent payments

**Issue ID:** AUD-001  
**Category:** Database  
**Severity:** High  
**Status:** Verified  
**Affected page or feature:** Reviews can reference nonexistent payments  
**File location:** `backend/app/services/review_service.py:21`  
**Expected behavior:** Only payments in the active dataset should accept decisions.  
**Actual behavior:** The isolated regression probe returned HTTP 200 and persisted one decision with zero matching payments.  
**Evidence:** probes.json: ghost-review  
**Root cause:** The service checks for an active run but does not check transaction membership.  
**Recommended fix:** Resolve and validate the payment against the pinned dataset and run before writing the decision.  
**Verification steps:** Add regression coverage for missing and inactive dataset records, asserting no review or audit record is saved.  
**Estimated effort:** Medium  
**Dependencies:** None

## AUD-003 — Inactive dataset deletion leaves dependent records

**Issue ID:** AUD-003  
**Category:** Database  
**Severity:** High  
**Status:** Verified  
**Affected page or feature:** Inactive dataset deletion leaves dependent records  
**File location:** `backend/app/repositories/datasets.py:38`  
**Expected behavior:** Dataset removal should apply an explicit policy to all dependent data.  
**Actual behavior:** The disposable deletion probe left six model runs, 24 alerts and two reviews after removing transactions.  
**Evidence:** probes.json: inactive-delete-orphans  
**Root cause:** Interactive deletion and scheduled retention have different cascade scopes.  
**Recommended fix:** Implement one lifecycle policy for dataset children, preserving regulated audit evidence separately and adding resumable cleanup.  
**Verification steps:** Test bundle and CSV cleanup against the stated retention policy and verify all remaining references.  
**Estimated effort:** Medium  
**Dependencies:** AUD-002
