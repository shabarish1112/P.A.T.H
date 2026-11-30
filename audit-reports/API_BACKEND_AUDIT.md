# Api Backend Audit

The inventory lists 35 declared operations. Alias-based dependencies and auth-specific operations require semantic reading alongside the AST output. Response schemas exist for most routes; bundle and some supervised responses are generic dictionaries. Private cache headers, cursor-based transactions, active dataset/run checks and explicit validation are present. Production CORS, multi-worker concurrency and proxy timeouts were not exercised.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 1 | 0 | 0 | 1 |
| Medium | 2 | 0 | 0 | 2 |
| Low | 0 | 0 | 0 | 0 |

## AUD-005 — Automatic analysis is not restart-resilient

**Issue ID:** AUD-005  
**Category:** API  
**Severity:** High  
**Status:** Verified  
**Affected page or feature:** Automatic analysis is not restart-resilient  
**File location:** `backend/app/routes/datasets.py:56`  
**Expected behavior:** Accepted jobs should resume or be durably retried after process interruption.  
**Actual behavior:** The job record persists, but execution is an in-process background task. Status recovery marks stale jobs failed instead of resuming them.  
**Evidence:** Source and docs/AUTOMATIC_ANALYSIS.md; no production crash test performed  
**Root cause:** No durable job dispatcher or retry worker.  
**Recommended fix:** Persist dispatch intent and use a worker with bounded retries and idempotent result publication.  
**Verification steps:** Restart the staging worker during each model and confirm the job resumes or retries without duplicate publication.  
**Estimated effort:** Large  
**Dependencies:** AUD-002

## AUD-019 — Extreme money input escapes normal CSV validation

**Issue ID:** AUD-019  
**Category:** API  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Extreme money input escapes normal CSV validation  
**File location:** `backend/app/services/dataset_service.py:128`  
**Expected behavior:** Unsupported monetary values should yield a predictable row-level validation error.  
**Actual behavior:** An isolated validation probe raised OverflowError when converting a finite but unsupported amount to paise.  
**Evidence:** probes.json: money-overflow  
**Root cause:** Float finiteness is checked before scaling; representable paise bounds and precision are not validated.  
**Recommended fix:** Use Decimal with explicit precision and maximum bounds before integer conversion.  
**Verification steps:** Add boundary and rounding tests and confirm invalid rows never cause an unhandled exception.  
**Estimated effort:** Small  
**Dependencies:** None

## AUD-020 — Dashboard comparisons do not enforce comparability

**Issue ID:** AUD-020  
**Category:** API  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Dashboard comparisons do not enforce comparability  
**File location:** `backend/app/repositories/models.py:72`  
**Expected behavior:** A comparative metric should identify which dataset, model and budget it compares.  
**Actual behavior:** The previous run is selected by creation time, without matching model, dataset, budget or period.  
**Evidence:** Source: previous_run and analytics summary/trend  
**Root cause:** A chronological predecessor is treated as comparable by default.  
**Recommended fix:** Expose comparison provenance and require comparable scope or visibly label unmatched comparisons.  
**Verification steps:** Use different models, budgets and periods and verify comparisons are labeled or suppressed.  
**Estimated effort:** Medium  
**Dependencies:** AUD-007
