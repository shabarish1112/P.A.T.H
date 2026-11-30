# Human validation
Open /forensics/alerts, choose a detection, inspect contextual observations and source links, then record an evidence-backed outcome. Available states include assigned, under_review, requires_evidence, legitimate_unusual, data_inconsistency, escalated, resolved and closed.

Every decision appends a revision with actor, assignee, timestamp and reason. Expected revision and a unique dataset/alert/revision index reject concurrent stale submissions. Only active reviewer/admin assignees are valid. Analysts cannot write; a reviewer cannot act for another assignee. Administrators may assign explicitly through the API.

Inference uses insert-only alert identities and does not erase decisions. Reviewer findings remain independent of protected synthetic labels. This queue is linked from the existing Anomaly Explorer; the legacy transaction review collection remains separate to preserve compatibility.

