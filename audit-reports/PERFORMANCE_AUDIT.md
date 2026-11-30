# Performance Audit

The build reported 74.59 kB entry JS (19.89 kB gzip), 218.75 kB React chunk, 40.61 kB router and 30.29 kB CSS. Browser timings include local navigation, fixture API calls and network-idle waiting, and are not Core Web Vitals. No sustained concurrency/load test or production query plan was run. Test index and cache changes against measurements.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 0 | 0 | 0 | 0 |
| Medium | 1 | 1 | 0 | 2 |
| Low | 0 | 0 | 0 | 0 |

## AUD-023 — Repeated context aggregation may scale poorly

**Issue ID:** AUD-023  
**Category:** Performance  
**Severity:** Medium  
**Status:** Suspected  
**Affected page or feature:** Repeated context aggregation may scale poorly  
**File location:** `backend/app/repositories/transactions.py:65`  
**Expected behavior:** Common drill-down reads should remain responsive at realistic volume.  
**Actual behavior:** Investigation repeats grouped lookups across vendor, agency and scheme; the dashboard repeats context calculations for up to five critical records. Production execution plans were not captured.  
**Evidence:** Transaction repository, insight service and Mongo index inventory; synthetic browser timing is not a production benchmark.  
**Root cause:** Multiple per-record aggregates and limited entity/date indexes.  
**Recommended fix:** Measure explain plans first, then add targeted composite indexes or batch/precompute only verified hot paths.  
**Verification steps:** Benchmark realistic isolated data and compare scanned records and p95 before and after.  
**Estimated effort:** Medium  
**Dependencies:** AUD-006

## AUD-024 — All page modules load eagerly

**Issue ID:** AUD-024  
**Category:** Performance  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** All page modules load eagerly  
**File location:** `frontend/src/App.jsx:6`  
**Expected behavior:** Initial navigation should load only the code needed for its route when that reduces measurable cost.  
**Actual behavior:** All page modules are statically imported, including administration and investigation. The production entry chunk is about 74.6 kB raw before shared dependencies.  
**Evidence:** App imports and Vite build output; no field-performance claim.  
**Root cause:** Routes have no lazy boundaries.  
**Recommended fix:** Measure a cold load, then lazy-load low-traffic routes if it improves load time.  
**Verification steps:** Compare initial JS and route latency on the same throttled browser setup.  
**Estimated effort:** Small  
**Dependencies:** None
