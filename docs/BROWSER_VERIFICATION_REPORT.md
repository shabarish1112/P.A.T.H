# Browser verification — closure increment

Real Vite/React, FastAPI and MongoDB were used. No HTTP mocks were used in browser checks. Installed Microsoft Edge ran through Playwright with E2E_BROWSER_CHANNEL=msedge, API port18000 and UI port5178.

## Actual runs

- Original national composite passed in the latest run: 11.5s. It covers login, canonical/master financial totals, historic profile, source financial/credential/timeline tabs, transaction -> investigation -> invoice -> contract -> project/agency traceability, geographic drill-down, search, dataset rollback/reactivation, anonymous and analyst administration denials and protected label exclusion.
- Closure composite passed after repairs: 9.7s test /12.8s runner. It covers earlier-date contractor ownership, comparison with2022, live compliance snapshot, seeded observation history, creation of a separate simulated case, assignment as a new immutable revision, financial-document watermark, real preview and browser download.
- An earlier combined run passed both scenarios in37.7s. Subsequent changes were verified with separate runs; do not interpret the earlier combined timing as the latest final timing.

## Failures found and repaired

List-to-detail navigation initially reused the previous list result for one render and crashed while formatting an absent status. Detail rendering now validates record identity and tolerates an absent status. The initial browser case test incorrectly reused and advanced a seeded case on every run; it now creates its own case. A Windows terminal encoding artifact in its revision-heading assertion was replaced with an ASCII-safe assertion. No test timeout or security constraint was weakened.

## Full A-H acceptance coverage

| Workflow | Evidence | Remaining substeps |
|---|---|---|
| A historical identity | Earlier profile plus source financial/credentials; new comparison reads persisted ownership | Explicit browser assertions for every director/classification/portfolio value |
| B two-date comparison | Earlier vs2022 ownership change, persisted state sections | Automated assertions for every compared field and source-event match |
| C case workflow | Real case creation, assignment, revision history | Full response/findings/resolution browser path; service state machine is unit tested |
| D documents | Real preview, watermark, history and download | Every contract/invoice chain, previous-version download and role-denied UI paths |
| E financial filters | Unfiltered canonical/master totals match | Universal FY/state/department/sector combination and export parity |
| F geography | District -> project -> contractor links | Complete country/state/district/agency path with universal context persistence |
| G protection | Baseline rollback/reactivation, retained records and source count checks | Broader concurrent cache/load isolation |
| H unauthorized actions | Existing admin/labels/anonymous browser checks; new restricted-document/assigned-case HTTP tests | Full browser negative path for each new case/document restriction |

Screenshots were captured and inspected: .local/closure-history.png, .local/closure-case.png, .local/closure-document.png. Playwright test-results/report are local run artifacts. HTTP/backend authorization tests supplement, but do not replace, the missing browser substeps above.

Level2 browser acceptance is partial. No production deployment or real-device mobile verification is claimed.

## Level 3 actual Edge verification, 27 November 2026

frontend/e2e/intelligence.spec.js: two tests passed, no retries. Verified financial-year scope, expenditure ranking, equivalent ledger navigation, separate actual internal/external flow evidence, budgets/procurement/project/payment evidence, risk coverage empty state and printable report download. Screenshots .local/level3-financial-flow.png and .local/level3-financial-risk.png were captured; risk screenshot inspected.

An initial risk assertion incorrectly required an evidence table when no configured threshold was crossed. The page now explains this state and retains payment/procurement evidence links; rerun passed. These two workflows are representative, not completion of every A–H substep. Mobile hardware, all role-negative browser paths, lifecycle-specific financial drill-downs and full source-chain browser review remain unverified. Backend authorization and accounting tests supplement them.

## Level 4 verification — 29 November 2026

Actual Edge run: e2e/forensics.spec.js, four tests passed without retries in 50.7 seconds when executed sequentially. Verified browser training submission/feature generation/registration, research evaluation and activation, asynchronous inference, validation-only threshold preview, alert-detail evidence, an append-only human review, contractor forensic empty/result context, historical ownership/award graph, and real dataset switching with model/alert isolation and restoration.

A real stale-response crash during list-to-detail navigation was reproduced and fixed by resetting view state by route identity; a regression covers that transition. Earlier competing backend/Edge runs caused a 45-second training wait to expire; an asynchronous dataset-selection race was corrected by awaiting the actual selection response. Sequential rerun passed without increasing timeouts.

Evidence captured and inspected: .local/level4-alert-investigation.png and .local/level4-historical-graph.png; .local/level4-model-laboratory.png also captured. Fixed-position navigation can appear partway through a full-page screenshot after scrolling; this capture artifact is not claimed as layout validation. Browser A–H coverage is partial: no full unseen-entity evaluation, arbitrary graph expansion, every evidence-document click, explicit UI assignment to another reviewer, UI threshold-apply history or full rollback sequence is claimed. Backend tests cover activation/rollback, threshold revisions, roles and immutable histories.


## Level 4.1 verification - 29 November 2026

The real Edge browser test `frontend/e2e/research.spec.js` passed without retries. It opened the original label-survival table and 25 validation experiments; changed threshold from 0.5 to 0.95 against actual stored validation scores and verified alert volume did not increase; displayed the failed promotion checks and real precision-recall/ROC curves; opened a specific false-negative payment, waited for its stored evidence, and followed both contractor and project context links. It confirmed that the consumed benchmark rejects another experiment (409). Switching to the protected baseline returned no research benchmarks/diagnostics and denied the national research-record lookup (404); the original national selection was restored in finally.

A real usability defect was fixed: capacity calculation unnecessarily reloaded/unmounted the panel and hid its results. It now retains the expanded form/results; a focused regression asserts that state. Initial test-only failures were an over-short login readiness check, an incorrectly encoded punctuation locator, and capturing the evidence before it loaded. The final test waits for actual content.

Evidence captured and inspected: `.local/level4-1-diagnostics.png` and `.local/level4-1-research-record.png`. Fixed navigation can appear partway down long full-page screenshots; this capture artifact is not treated as a product layout defect. Raw controlled evidence is intentionally distinguishable from original operational records and omits protected construction labels.

Acceptance-workflow limits: A/B diagnostics and D/E/F results/capacity/evidence were exercised. C's 25 actual training experiments ran through authenticated API/background jobs; their persisted results were inspected in the browser, not rerun after consuming the holdout. G's qualifying-model registration/inference/review chain cannot honestly be demonstrated because no model passed. Existing unit tests cover qualified-fixture activation/rollback and review semantics; those do not qualify this real model. H tested experiment/diagnostic/evidence isolation; model/feature/role isolation also has backend tests and prior Level 4 checks. This is representative browser coverage, not every A-H substep, physical mobile hardware or production validation.

Final expanded Edge rerun: 1 passed, no retries; 32.5 seconds for the test. It additionally verified POST activation of an unqualified registry model returns 409. No model was promoted or activated.

## Level 5 browser verification — 2026-11-30

Actual Edge/API/MongoDB A–J workflow passed with zero retries: financial exception referral; investigator/supervisor assignment; tasks; contractor/project/invoice/payment source traversal; bounded graph evidence attachment; simulated response/review; source-backed finding; independent supervisor approval; decision; 500-paise obligation and actual settled cash; closure with zero outstanding; watermarked HTML download and actual PDF creation; read-only mutation denial; separate research-alert human review with activation blocked. A later checkpoint replay passed in 14.8 seconds and another in 28.3 seconds including the subsequent mobile-test failure described below.

The first mobile/custody test used an incorrect expected heading; the actual page title was correct. After fixing that assertion, custody journal visibility and 390x844 mobile overview/no horizontal page overflow passed (16.7 seconds, no retries). These are separate persisted checkpoint replays, not erased/recreated favorable cases. Synthetic fixture datasets are isolated from the national population and the national selection is restored in finally blocks. Prior browser failures remain historical evidence; no claim that all older browser suites were rerun is made.

Private screenshots, HTML/PDF and result metadata are under ignored `.local/level5-*`. Mobile responsive behavior is browser-emulated, not real-phone verified. PDF creation was verified, but text extraction and legal-signature validation were not performed.
