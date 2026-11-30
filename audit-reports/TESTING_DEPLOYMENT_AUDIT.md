# Testing Deployment Audit

The local test suite is green but the release gate is not. Docker engine unavailable; do not treat static manifests as tested containers. No hosted service, release, migration, backup, image scan or third-party production system was exercised.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 1 | 0 | 1 | 2 |
| Medium | 0 | 0 | 0 | 0 |
| Low | 0 | 0 | 0 | 0 |

## AUD-004 — Committed admin E2E workflow fails

**Issue ID:** AUD-004  
**Category:** Deployment  
**Severity:** High  
**Status:** Verified  
**Affected page or feature:** Committed admin E2E workflow fails  
**File location:** `frontend/e2e/path.spec.js:16`  
**Expected behavior:** The release gate should exercise the current upload-to-review journey.  
**Actual behavior:** One test passed and the admin workflow failed on two matching Datasets links. Subsequent selectors still assume a manual run and the older investigation UI.  
**Evidence:** committed-e2e.txt  
**Root cause:** The suite no longer matches the sidebar/header navigation and automatic-analysis flow.  
**Recommended fix:** Scope navigation, distinguish the two upload forms, wait on the automatic job, and use current investigation selectors.  
**Verification steps:** Run both original scenarios plus ZIP and reviewer flows against disposable Mongo-backed staging.  
**Estimated effort:** Medium  
**Dependencies:** None

## AUD-006 — Production Docker, TLS, and restore rehearsal

**Issue ID:** AUD-006  
**Category:** Deployment  
**Severity:** High  
**Status:** Not Verified  
**Affected page or feature:** Production Docker, TLS, and restore rehearsal  
**File location:** `docker-compose.prod.yml:9`  
**Expected behavior:** A clean production-like stack should boot, enforce TLS and least privilege, and restore from backup.  
**Actual behavior:** The Docker CLI could not connect to its engine. No production deployment, TLS handshake, container scan, or backup restoration was exercised.  
**Evidence:** Docker command returned missing dockerDesktopLinuxEngine pipe; manifests inspected.  
**Root cause:** Environment unavailable; operational controls may exist outside the repository.  
**Recommended fix:** Run a disposable deployment and an encrypted backup/restore drill; retain test evidence and RPO/RTO.  
**Verification steps:** Confirm readiness, TLS, grants, image scan and restore in an isolated stack.  
**Estimated effort:** Large  
**Dependencies:** AUD-004
