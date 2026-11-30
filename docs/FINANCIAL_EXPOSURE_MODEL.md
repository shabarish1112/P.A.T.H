# Financial exposure model

All stored financial values are strict integer paise; unknown values remain null rather than becoming zero. No score is converted into money.

Observed transaction value sums unique source ledger records. Estimated and under-investigation exposure use the latest estimate per case/type/canonical financial key, then the maximum across correlated cases sharing that key. This avoids summing duplicate concerns. Verified discrepancy uses only current independently approved accounting-inconsistency findings; superseded findings are excluded. Established loss remains unknown without an implemented authoritative determination mechanism.

Recoverable amount comes from formally authorized, evidence-backed obligations. Actual recovered cash comes only from linked settled ledger transactions matching the obligation contractor/agency and value. Transaction IDs cannot be allocated twice. Outstanding = authorized obligation minus accepted settlements. Recovery adjustments preserve history and cannot reduce below cash already received or exceed the approved discrepancy.

These measures are different stages, not amounts to add together. Correlation uses explicit canonical source keys; reviewers remain responsible for correctly identifying distinct versus overlapping financial events.
