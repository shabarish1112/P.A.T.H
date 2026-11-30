# Investigator role permissions

Existing global admin/analyst/viewer authentication remains. Dataset-scoped investigation grants add specialties; an admin does not acquire case-write permissions merely by being an admin.

| Specialty | Capability |
|---|---|
| Director | Assignment, oversight, independent review, recovery and full case work |
| Senior investigator | Assigned case workflow, evidence, responses and financial analysis |
| Financial analyst | Referrals, evidence and financial estimates |
| Government auditor | Referrals and evidence |
| Evidence officer | Evidence/custody management |
| Department reviewer | Scoped responses |
| Research analyst | Restricted research investigation access |
| Read only | Scoped case reading and permitted reports |
| Technical administrator | Global admin configuration/grants; case writes require explicit specialty |

Department grants must cover every attached department. Restricted notes/evidence require director, senior investigator or evidence-officer privilege. Assignment and task ownership constraints apply server-side. A finding author cannot approve their own finding. Scope violations return 403, stale revisions 409, invalid typed inputs 422. Research model-report administration retains the pre-existing admin restriction; a research specialty does not bypass protected-label permissions.
