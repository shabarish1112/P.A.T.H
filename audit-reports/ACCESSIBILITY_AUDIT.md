# Accessibility Audit

Target: [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). Axe ran on the 12 populated route variants at 375 and 1440 px. Four results refer to one shared chart issue. No screen-reader certification, manual zoom conformance, or claim that all controls satisfy WCAG. The target size criterion has [spacing and equivalent-control exceptions](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum). Existing semantic headings, form labels, keyboard row activation and mobile focus handling are useful foundations.

| Severity | Verified | Suspected | Not Verified | Total |
|---|---:|---:|---:|---:|
| Critical | 0 | 0 | 0 | 0 |
| High | 0 | 0 | 0 | 0 |
| Medium | 3 | 0 | 0 | 3 |
| Low | 0 | 0 | 0 | 0 |

## AUD-012 — Chart labels scroll but cannot receive keyboard focus

**Issue ID:** AUD-012  
**Category:** Accessibility  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Chart labels scroll but cannot receive keyboard focus  
**File location:** `frontend/src/components/Charts.jsx:43`  
**Expected behavior:** A keyboard user can focus and scroll a region that contains clipped information.  
**Actual behavior:** Axe reported scrollable-region-focusable on Dashboard and Visual Analytics at both tested widths.  
**Evidence:** browser-audit.json: four instances on .chart-labels  
**Root cause:** The scroll region contains labels but no focusable descendant or focusable region.  
**Recommended fix:** Make the named region focusable or replace overflow with reflow; add an accessible values table.  
**Verification steps:** Repeat axe and keyboard scrolling tests at desktop and mobile sizes.  
**Estimated effort:** Small  
**Dependencies:** None

## AUD-013 — Chart has no equivalent structured data view

**Issue ID:** AUD-013  
**Category:** Accessibility  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Chart has no equivalent structured data view  
**File location:** `frontend/src/components/Charts.jsx:15`  
**Expected behavior:** Trend values should be available without interpreting the graphic or hovering.  
**Actual behavior:** The image exposes a generic label; exact values are attached to SVG hover titles with no equivalent data table.  
**Evidence:** Chart source and populated chart screenshots  
**Root cause:** Visual and hover details are not exposed in a structured alternative.  
**Recommended fix:** Provide a compact expandable table with period, current and previous counts.  
**Verification steps:** Verify keyboard and screen reader access to exact values for every period.  
**Estimated effort:** Small  
**Dependencies:** AUD-012

## AUD-014 — Clickable rows lack a native navigation affordance

**Issue ID:** AUD-014  
**Category:** Accessibility  
**Severity:** Medium  
**Status:** Verified  
**Affected page or feature:** Clickable rows lack a native navigation affordance  
**File location:** `frontend/src/components/DataTable.jsx:39`  
**Expected behavior:** Transaction navigation should expose an identifiable action to assistive technologies.  
**Actual behavior:** The row is focusable and handles Enter and Space, but retains row semantics and its transaction cell is not a link.  
**Evidence:** DataTable.jsx and Transactions/Anomaly Explorer rendered controls  
**Root cause:** Navigation is attached to a generic table row.  
**Recommended fix:** Render a native link in the transaction cell; retain row click as an enhancement if useful.  
**Verification steps:** Verify link discovery in a screen reader and keyboard activation without redundant tab stops.  
**Estimated effort:** Small  
**Dependencies:** None
