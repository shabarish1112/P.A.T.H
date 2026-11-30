# Ui Ux Audit

The established design uses dark surfaces, Inter, compact token-based panels and a fixed desktop rail with mobile drawer. Preserve it. The 84-screen sweep found no page-level horizontal overflow or uncaught page errors in the synthetic fixture. Interior horizontal overflow is recorded separately.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 0 | 0 | 0 | 0 |
| Medium | 2 | 0 | 0 | 2 |
| Low | 0 | 0 | 0 | 0 |

## AUD-007 — Active anomalies is a Top-K selection count

**Issue ID:** AUD-007  
**Category:** UI  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Active anomalies is a Top-K selection count  
**File location:** `frontend/src/pages/Dashboard.jsx:50`  
**Expected behavior:** The metric should state whether it counts saved review candidates or threshold exceedances.  
**Actual behavior:** The dashboard uses the count of persisted Top-K alerts. A completed 1,000-payment fixture displayed 50 with the default budget.  
**Evidence:** Dashboard screenshot and analytics_service.py summary; no all-payment threshold count exists.  
**Root cause:** A review budget is presented as the anomaly population.  
**Recommended fix:** Rename it to Payments selected for review. If needed, add a separately defined count above an explicit threshold.  
**Verification steps:** Use datasets larger than K and demonstrate that the two counts have different, documented meanings.  
**Estimated effort:** Small  
**Dependencies:** None

## AUD-008 — Horizontal navigation and tables lack a visible scroll cue

**Issue ID:** AUD-008  
**Category:** UI  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Horizontal navigation and tables lack a visible scroll cue  
**File location:** `frontend/src/index.css:1338`  
**Expected behavior:** Users should see that more links or columns are available without changing the scrollbar preference.  
**Actual behavior:** Rendered navigation and tables can have scrollWidth greater than clientWidth with hidden scrollbars. No whole-page overflow was observed.  
**Evidence:** browser-audit.json nav/table geometry and mobile screenshots  
**Root cause:** Horizontal scrolling is intentional but has limited visual affordance.  
**Recommended fix:** Add subtle overflow cues or accessible next/previous controls, preserving hidden native scrollbars.  
**Verification steps:** Check touch and keyboard access to last columns and navigation links at 320–768 px.  
**Estimated effort:** Small  
**Dependencies:** None
