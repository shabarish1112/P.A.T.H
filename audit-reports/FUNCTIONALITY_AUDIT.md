# Functionality Audit

See FEATURE_INVENTORY.md for route, role, data and test coverage. Mock-backed browser tests do not establish production persistence. Existing E2E failure is distinct from a failed application upload; the backend suite verifies the upload workflows.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 0 | 0 | 0 | 0 |
| Medium | 4 | 0 | 0 | 4 |
| Low | 0 | 0 | 0 | 0 |

## AUD-009 — Alert explorer cannot page through larger budgets

**Issue ID:** AUD-009  
**Category:** Functional  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Alert explorer cannot page through larger budgets  
**File location:** `frontend/src/pages/Anomalies.jsx:18`  
**Expected behavior:** Users should be able to inspect all saved alerts for the configured budget.  
**Actual behavior:** The page requests up to 500 alerts without pagination, while model configuration supports Top-K up to 5,000.  
**Evidence:** Anomalies.jsx and schemas/models.py  
**Root cause:** Listing and model limits do not align.  
**Recommended fix:** Add stable rank cursor pagination and display returned and total counts.  
**Verification steps:** Run a fixture with more than 500 saved alerts and reach the last rank without gaps.  
**Estimated effort:** Medium  
**Dependencies:** None

## AUD-010 — Review history cannot retrieve earlier runs

**Issue ID:** AUD-010  
**Category:** Functional  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Review history cannot retrieve earlier runs  
**File location:** `backend/app/services/review_service.py:63`  
**Expected behavior:** Authorized reviewers should be able to retrieve retained historical decisions.  
**Actual behavior:** The isolated rerun retained two prior reviews but returned zero in the current-run history.  
**Evidence:** probes.json: history-after-rerun  
**Root cause:** API and UI intentionally scope to the active run with no historical selector.  
**Recommended fix:** Add a dataset/run filter and cursor pagination with explicit permissions.  
**Verification steps:** Record decisions, rerun analysis, and retrieve both current and earlier decisions.  
**Estimated effort:** Medium  
**Dependencies:** AUD-003

## AUD-011 — User management UI omits lifecycle actions

**Issue ID:** AUD-011  
**Category:** Functional  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** User management UI omits lifecycle actions  
**File location:** `frontend/src/pages/Admin.jsx:88`  
**Expected behavior:** An administrator should be able to manage provisioned access from the management screen.  
**Actual behavior:** The page supports creation and listing. Role change, deactivation and reset exist as server endpoints only.  
**Evidence:** Admin source and 1440 screenshot; backend routes/users.py  
**Root cause:** UI was not wired to existing lifecycle endpoints.  
**Recommended fix:** Add confirmation-backed controls and use the existing self/last-admin protections.  
**Verification steps:** Test an authorized change, denied analyst attempt, last-admin protection and session invalidation.  
**Estimated effort:** Medium  
**Dependencies:** None

## AUD-021 — Tied scores can all receive Critical priority

**Issue ID:** AUD-021  
**Category:** Functional  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Tied scores can all receive Critical priority  
**File location:** `backend/app/ml/engine.py:68`  
**Expected behavior:** Priority should distinguish review order and explain ties without overstating evidence.  
**Actual behavior:** All 100 identical test scores were labeled Critical.  
**Evidence:** probes.json: risk-ties  
**Root cause:** Inclusive percentile comparisons classify every score at the highest tied boundary.  
**Recommended fix:** Define and document tie-aware priority behavior and distinguish relative rank from absolute evidence.  
**Verification steps:** Test constant scores, boundary ties and ordinary distributions.  
**Estimated effort:** Medium  
**Dependencies:** AUD-007
