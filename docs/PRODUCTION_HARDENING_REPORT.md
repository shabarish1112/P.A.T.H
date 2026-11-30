# Production hardening evidence and limits

New command bodies forbid unknown fields, bound text/list/money sizes and constrain identifiers. Regex search escapes user text. Pagination is bounded. Selected-dataset source lookups prevent cross-dataset reference substitution. Document content is plain text, SHA-256 checked and watermarked; authenticated previews/downloads are non-cacheable. No remote URLs, file paths or executable uploads are accepted by these endpoints.

Tests exercise analyst write denial, assigned-reviewer denial, admin-only sensitive actions, restricted document denial, cross-dataset absence, stale revision conflicts, immutable history and tampering detection. Existing security/retention/activation/ground-truth protections remain in their original services. Audit intent is written before revision insertion; a failed insert is not represented as a completed decision.

Local verification uses the isolated container's development administrator credential. This does NOT verify least-privilege deployment credentials. No production deployment, TLS termination, encrypted-backup restore drill, external error-monitoring integration or concurrent load test was completed in this increment. Existing backup/configuration guidance is not equivalent to executing those controls. Preserve baseline collections and take an independently verified backup before deployment migration.

Enrichment uses deterministic IDs, a per-dataset lease, progress records and ready/failed publication gating. Failed jobs are hidden, retries compare seed checksums, and ready reruns return existing results without duplicating records. A changed seed generator must use a new migration name. Recovery of abandoned jobs requires waiting for the lease to expire; no destructive cleanup is automatic.


Status: Level 2 remains partially complete. See LEVEL_2_COMPLETION_REPORT.md for outstanding acceptance criteria.
