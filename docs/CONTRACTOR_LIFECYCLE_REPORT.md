# Contractor lifecycle implementation

The published additive job `level2-closure-v1` contains 19,700 event records, 35,700 business-state versions and 1,000 additional synthetic person records. Existing source collections were not rewritten. Ten deterministic illustrative trajectories cover stable, expanding, local, regional, national, specialist, distressed, recovering, dormant and closed businesses; these are not population statistics.

Identity, ownership, registration/classification, address, capability, equipment, operating regions, compliance and financial-capacity records are persisted. Source events link to state versions. The existing paginated timeline now includes published lifecycle events and financial statements. Contractor profiles expose effective-date/knowledge-date snapshots and two-date comparison. New person references resolve through scoped lifecycle evidence.

Registration validity and inactive business status affect the displayed simulated eligibility decision. Publication checks reject awards dated after simulated inactivity. No new award-writing service exists: this is not a universal procurement authorization engine.

Not implemented: the complete requested merger, acquisition, JV, subcontract, management-role and operational event catalogue; agency restructures, project-status versions and contract-amendment versions. Additional event types require a new named migration; do not change a published migration's seeded content.

Evidence: backend/app/government/lifecycle.py, profiles.py, timeline.py; backend/tests/test_governance.py; frontend/components/LifecyclePanel.jsx; frontend/e2e/closure.spec.js.


Status: Level 2 remains partially complete. See LEVEL_2_COMPLETION_REPORT.md for outstanding acceptance criteria.
