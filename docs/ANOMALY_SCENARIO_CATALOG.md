# Scenario observability and limitations

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

| Supported category | Observable evidence/features | Construction/difficulty |
| --- | --- | --- |
| historical_amount | vendor mean/median/MAD, amount | Four amount factors; local-history difficulty |
| duplicate_settlement | prior payment reference, invoice source | Related precursor/payment pair |
| allocation_mismatch | allocation_error | Four mismatch magnitudes |
| excess_payable | invoice_ratio and invoice_net_error | Four ratios; may co-occur with arithmetic inconsistency |
| invoice_net_inconsistency | invoice_net_error | Four deduction adjustment magnitudes |
| unlinked_reversal | unlinked_reversal | Binary missing-original-reference condition |
| payment_frequency | rolling counts and previous interval | Four-payment related burst; severity levels not independently established |
| excess_certified | certified_ratio | Four ratio magnitudes |
| outside_approved_hours | cyclic hour and outside_approved_hours | Binary approval-hours inconsistency; approved night controls remain negative |

No scenario/category/group identifier enters a predictive matrix. Magnitude factors are 1.1, 1.5, 3 and 8 where applicable; binary cases and fixed-size bursts do not claim four distinct severity levels. Controlled conditions are review observations, not fraud. Legitimate approved changes and shared ownership are not labelled inherently anomalous.

The remaining proposed procurement eligibility, bid distributions, capacity, credential validity, retention, approved contract variations, independent physical progress, ownership/network concentration and shared-account scenarios are not constructed in this cohort. Their necessary records or validated feature definitions are absent; no fake labels or placeholder detection claims are made. Graph/peer/seasonal ablations remain unavailable.
