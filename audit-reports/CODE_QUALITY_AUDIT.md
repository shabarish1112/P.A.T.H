# Code Quality Audit

FastAPI routes/services/repositories and React pages/components/hooks provide recognizable boundaries. Preserve explicit service and repository ownership. The remaining lifecycle and queue logic should be consolidated where it removes proven inconsistency. Do not refactor just to reduce line count.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 0 | 0 | 0 | 0 |
| Medium | 0 | 0 | 0 | 0 |
| Low | 2 | 0 | 0 | 2 |

## AUD-025 — Formatter check fails on a committed fixture

**Issue ID:** AUD-025  
**Category:** Quality  
**Severity:** Low  
**Status:** Verified  
**Affected page or feature:** Formatter check fails on a committed fixture  
**File location:** `frontend/tests/fixtures/investigation.json:1`  
**Expected behavior:** Formatting checks should pass on a clean checkout and ignore generated files.  
**Actual behavior:** The formatter flagged this fixture plus two ignored local artifacts. The tracked fixture is sufficient to fail the gate.  
**Evidence:** npm run format:check output and tracked fixture  
**Root cause:** Repository-wide formatting includes generated paths and the fixture is not formatted.  
**Recommended fix:** Format the fixture and configure ignore rules for generated test evidence and local tooling.  
**Verification steps:** Run the formatter on a clean checkout and after generating test results.  
**Estimated effort:** Small  
**Dependencies:** None

## AUD-026 — Waiting guidance still directs users to manual ML

**Issue ID:** AUD-026  
**Category:** Quality  
**Severity:** Low  
**Status:** Verified  
**Affected page or feature:** Waiting guidance still directs users to manual ML  
**File location:** `backend/app/services/insight_service.py:47`  
**Expected behavior:** Dashboard guidance should describe the automatic upload workflow.  
**Actual behavior:** The unscreened state still instructs users to run a model manually, despite automatic jobs being queued.  
**Evidence:** Insight service narrative and automatic job route  
**Root cause:** Copy predates automatic analysis.  
**Recommended fix:** Distinguish queued, running, failed and not-started states; link to the existing progress card.  
**Verification steps:** Check dashboard copy immediately after upload and on job failure.  
**Estimated effort:** Small  
**Dependencies:** None
