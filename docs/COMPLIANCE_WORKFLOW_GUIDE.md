# Compliance cases

Open `/compliance`, or use Compliance cases on an intelligence profile. Reviewers and administrators can register a synthetic observation against a real contractor in the active dataset. Choose a case category and state the observation and financial exposure. Backend validation checks linked contractors/projects/agencies/financial evidence and accessible document evidence.

Open a case, record a reason and advance its allowed status. The workflow supports assignment, review, requested/received response, findings, corrective action, resolution, closure, appeal and reopening. A response is mandatory when received; the finding type is mandatory for recorded findings. Observations, allegations, confirmed findings and exoneration are separate values. Scores never create violations. Recovery cannot exceed declared exposure.

Only the assigned reviewer or an administrator can change a case. Administrators may reassign another reviewer; appeals, reopening and sanction-category decisions require an administrator. Each successful action adds a revision. Stale revisions return 409. History remains readable. Case recovery is a recorded case amount, not a cash-ledger posting.

The seed has 100 open observations and 5,200 historical compliance versions across registration, financial audit, safety and illustrative tax applicability. Policy assumptions are explicitly synthetic, not statutory guidance. Full jurisdiction/contract-sensitive compliance policies, all 13 requested categories, complete geographic/departmental compliance KPIs and trends, final-decision/corrective-action structured fields and agency compliance are outstanding.


Status: Level 2 remains partially complete. See LEVEL_2_COMPLETION_REPORT.md for outstanding acceptance criteria.

The Compliance page now includes a database-backed latest-state status snapshot. Its notice explicitly states that it spans the selected dataset and does not apply contractor-list/geographic/department filters. Historical effective/known dates do apply.
