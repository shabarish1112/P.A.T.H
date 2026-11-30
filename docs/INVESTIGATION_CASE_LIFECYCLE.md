# Case lifecycle

Normal sequence: observation_received → preliminary_review → case_opened → investigator_assigned → evidence_collection → financial_analysis → response_requested → response_received → findings_drafted → supervisory_review → decision_recorded → corrective_action → closed.

Supported alternate outcomes include legitimate_unusual, insufficient_evidence, data_quality, referred, returned, closed_no_adverse, reopened and appealed. The API supplies currently allowed next states. Administrators can disable/re-enable supported edges through a versioned policy; they cannot introduce edges that bypass mandatory review.

Assign an active senior investigator and a different director supervisor. The investigator records source-backed findings and policy/limitations. The designated independent supervisor approves current finding versions; superseded versions do not contribute verified discrepancy. Decision requires all current findings approved. Recovery requires approved accounting evidence and a recorded formal decision. Closing/reopening preserves all previous versions and chronology.

No score alone proves wrongdoing. Research cases retain restricted research classification. Every command requires current revision, permissions, reason and source validations; stale edits return 409 and require refresh.
