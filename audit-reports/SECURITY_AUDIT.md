# Security Audit

Defensive source inspection, authorized test identities and isolated regression checks only. No production probing or exploit development. Argon2, token version checks, atomic refresh consumption, role dependencies, fixed ZIP entry names, size bounds and scoped Ollama references are strengths. [OWASP API4 guidance](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/) supports setting request budgets. Advisory output is evidence of known matches at scan time, not a security guarantee. No private environment values were reviewed or printed; full Git history secret clearance was not performed.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 0 | 0 | 0 | 0 |
| Medium | 3 | 1 | 0 | 4 |
| Low | 0 | 0 | 0 | 0 |

## AUD-015 — Temporary provisioning does not require a password change

**Issue ID:** AUD-015  
**Category:** Security  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Temporary provisioning does not require a password change  
**File location:** `backend/app/repositories/users.py:22`  
**Expected behavior:** A password described as temporary should require replacement at first sign-in.  
**Actual behavior:** The disposable account was created and signed in with must_change_password=false.  
**Evidence:** probes.json: temporary-password-not-forced  
**Root cause:** Creation lacks the flag that the reset flow sets.  
**Recommended fix:** Mark provisioned accounts as requiring a first change, or use a short-lived invitation.  
**Verification steps:** Verify protected routes remain blocked until the first password change.  
**Estimated effort:** Small  
**Dependencies:** None

## AUD-016 — Logout leaves an access-token validity window

**Issue ID:** AUD-016  
**Category:** Security  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Logout leaves an access-token validity window  
**File location:** `backend/app/services/auth_service.py:147`  
**Expected behavior:** Logout policy should clearly define and enforce how quickly access ends.  
**Actual behavior:** The isolated logout returned 200 and the same pre-logout access credential still authenticated a subsequent request.  
**Evidence:** probes.json: logout-access-window; values suppressed  
**Root cause:** Logout revokes refresh state, while access credentials expire independently.  
**Recommended fix:** If immediate invalidation is required, implement per-session revocation; otherwise document the bounded access window.  
**Verification steps:** Verify the declared logout policy with synthetic session tests, including multiple sessions.  
**Estimated effort:** Medium  
**Dependencies:** None

## AUD-017 — Development dependency advisory is outside current audit gate

**Issue ID:** AUD-017  
**Category:** Security  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Development dependency advisory is outside current audit gate  
**File location:** `backend/requirements-dev.in:2`  
**Expected behavior:** CI tooling should be audited as well as runtime packages.  
**Actual behavior:** pip-audit reported one advisory for pytest 8.4.2 in the development lock; runtime Python and npm checks reported none.  
**Evidence:** python-dev-advisories.json: PYSEC-2026-1845; suggested fixed version 9.0.3  
**Root cause:** The CI Python advisory check targets the runtime lock only.  
**Recommended fix:** Update and re-lock pytest with compatible plugins, and scan both lockfiles in CI.  
**Verification steps:** Run both dependency scans and rerun the Linux CI suite. No exploitation test is needed.  
**Estimated effort:** Small  
**Dependencies:** None

## AUD-018 — Expensive endpoints lack a uniform request budget

**Issue ID:** AUD-018  
**Category:** Security  
**Severity:** Medium  
**Status:** Suspected  
**Affected page or feature:** Expensive endpoints lack a uniform request budget  
**File location:** `backend/app/core/middleware.py:15`  
**Expected behavior:** Resource-heavy actions need bounded per-user cost at the application or edge.  
**Actual behavior:** Source shows login throttling, job leases, assistant capacity and upload bounds, but no shared per-principal budget for costly reads and jobs. Deployment limits were not verified.  
**Evidence:** Middleware, assistant service and Caddy configuration review; no load or abuse testing  
**Root cause:** Controls are local to individual operations.  
**Recommended fix:** Measure normal use, then add appropriate edge/application quotas and size limits while preserving user workflows.  
**Verification steps:** Validate throttling and recovery in authorized staging under agreed synthetic load.  
**Estimated effort:** Medium  
**Dependencies:** AUD-006
