# Logging Observability Audit

Structured request logs include request ID, status and timing. Error responses hide uncaught exception details, and model errors include job IDs. Health routes exist. Production sink, alert routing, PII redaction across all driver exceptions and on-call delivery were not verified. Do not log uploaded payment rows, passwords or model evidence.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 1 | 0 | 0 | 1 |
| Medium | 1 | 0 | 0 | 1 |
| Low | 0 | 0 | 0 | 0 |

## AUD-002 — Review write survives audit failure

**Issue ID:** AUD-002  
**Category:** Observability  
**Severity:** High  
**Status:** Verified  
**Affected page or feature:** Review write survives audit failure  
**File location:** `backend/app/routes/reviews.py:36`  
**Expected behavior:** Decision and audit event should commit together or expose a recoverable pending state.  
**Actual behavior:** With a synthetic audit failure, API returned 500 while one review persisted and no corresponding audit event existed.  
**Evidence:** probes.json: audit-after-mutation  
**Root cause:** The route writes the decision before calling the audit service without a common transaction or outbox.  
**Recommended fix:** Use a transaction on supported Mongo topology or a durable outbox with idempotent replay; assess other audited mutations too.  
**Verification steps:** Inject audit failures before and after commit and assert consistent API, database, and audit outcomes.  
**Estimated effort:** Large  
**Dependencies:** AUD-001

## AUD-022 — Assistant fallback causes are not surfaced operationally

**Issue ID:** AUD-022  
**Category:** Observability  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Assistant fallback causes are not surfaced operationally  
**File location:** `backend/app/services/assistant_service.py:83`  
**Expected behavior:** Operators should distinguish disabled provider, capacity limits and transient failures.  
**Actual behavior:** Users see fallback mode, but provider failure reasons are not emitted as safe structured operational events.  
**Evidence:** Source review of fallback paths and UI mode label; provider metrics not observed.  
**Root cause:** Fallback handles failure without categorizing it for monitoring.  
**Recommended fix:** Add bounded reason codes, latency and fallback metrics without logging evidence payloads.  
**Verification steps:** Inject timeouts and unavailable provider states in tests and verify redacted telemetry.  
**Estimated effort:** Small  
**Dependencies:** None
