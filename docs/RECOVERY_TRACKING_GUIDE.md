# Recovery tracking guide

1. Complete evidence analysis and draft an accounting finding with financial impact and canonical financial source.
2. Obtain approval from the assigned independent supervisor and record the formal decision.
3. A director creates the obligation against that finding, with amount, responsible contractor and authority/reference.
4. Record actual recovery using the canonical settled ledger transaction ID. The API checks contractor/agency, source amount, remaining obligation and duplicate allocations across cases.
5. Use recovery_adjustment with reason/current finding for an authorized revision. Existing settlements remain immutable; revised obligation cannot be below recovered cash.
6. Inspect recovered/outstanding values and export the recovery report before closure.

The browser verification fixture authorizes and settles 500 paise (₹5), reaching 0 outstanding. It is separate synthetic accounting-test data, not a claim that the national dataset contains a verified recoverable loss. No real payment instruction or collection integration is executed.
