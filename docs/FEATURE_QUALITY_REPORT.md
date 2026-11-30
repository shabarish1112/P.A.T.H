# Measured feature quality

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

| Feature | Rows | Missing fraction | Min | Median | Max | Variance | Cardinality | Constant |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| amount_log | 2828 | 0.0 | 11.860380031574888 | 12.687558477661709 | 14.799071451646117 | 0.21830202419902633 | 2822 | False |
| invoice_ratio | 2828 | 0.0 | 0.3448269305123313 | 0.344827432855939 | 8.00010789038337 | 0.024537484935293247 | 2554 | False |
| certified_ratio | 2828 | 0.0 | 0.3333333333333333 | 0.3333333333333333 | 8.000069067928308 | 0.02465218053123804 | 7 | False |
| approval_ratio | 2828 | 0.0 | 0.3333333333333333 | 0.3333333333333333 | 0.3333333333333333 | 3.0814879110195774e-33 | 1 | True |
| invoice_net_error | 2828 | 0.0 | -7.0 | 0.0 | 2.775002135301707 | 0.030306535695004723 | 13 | False |
| allocation_error | 2828 | 0.0 | 0.0 | 0.0 | 7.0 | 0.018912027624358944 | 7 | False |
| unlinked_reversal | 2828 | 0.0 | 0.0 | 0.0 | 1.0 | 0.00211713937609158 | 2 | False |
| prior_reference_seen | 2828 | 0.0 | 0.0 | 0.0 | 1.0 | 0.00211713937609158 | 2 | False |
| hour_sin | 2828 | 0.0 | -1.0 | -0.2588190451025208 | 0.7071067811865476 | 0.36774383691092377 | 10 | False |
| hour_cos | 2828 | 0.0 | -1.0 | -0.7071067811865479 | 0.8660254037844387 | 0.28818245170929446 | 11 | False |
| outside_approved_hours | 2828 | 0.0 | 0.0 | 0.0 | 1.0 | 0.0021171393760915794 | 2 | False |
| vendor_mean_ratio | 2828 | 0.0106 | 0.16576231544536188 | 0.8095026229285651 | 7.120481995778601 | 0.6131304751785563 | 2798 | False |
| vendor_median_ratio | 2828 | 0.0106 | 0.16576231544536188 | 1.0044862804458938 | 8.517315189970185 | 0.9103194114583553 | 2798 | False |
| vendor_mad_deviation | 2828 | 0.0173 | -8.288103957471943 | 0.02625764630694787 | 56.95828694233707 | 29.428095537640093 | 2779 | False |
| agency_mean_ratio | 2828 | 0.0106 | 0.16576231544536188 | 0.8095026229285651 | 7.120481995778601 | 0.6131304751785563 | 2798 | False |
| payments_7d | 2828 | 0.0 | 0.0 | 3.0 | 12.0 | 3.512400745024997 | 13 | False |
| payments_30d | 2828 | 0.0 | 0.0 | 13.0 | 27.0 | 22.50380114794668 | 28 | False |
| payments_90d | 2828 | 0.0 | 0.0 | 36.0 | 57.0 | 173.61485206032222 | 58 | False |
| payments_180d | 2828 | 0.0 | 0.0 | 61.0 | 105.0 | 795.3514666429262 | 105 | False |
| payments_365d | 2828 | 0.0 | 0.0 | 64.0 | 159.0 | 1604.7578273638637 | 159 | False |
| cash_30d_log | 2828 | 0.0 | 0.0 | 15.420915445454344 | 16.45956260745855 | 2.9228882598874595 | 2272 | False |
| previous_payment_days | 2828 | 0.0106 | 1.0 | 2.0 | 49.0 | 7.67491547878833 | 24 | False |
| fiscal_position | 2828 | 0.0 | 0.0 | 4.0 | 11.0 | 13.518366046546053 | 10 | False |

Training high-correlation pairs:

| First | Second | Correlation |
| --- | --- | --- |
| vendor_mean_ratio | vendor_median_ratio | 0.98315 |
| vendor_mean_ratio | vendor_mad_deviation | 0.96564 |
| vendor_mean_ratio | agency_mean_ratio | 1.0 |
| vendor_median_ratio | vendor_mad_deviation | 0.97245 |
| vendor_median_ratio | agency_mean_ratio | 0.98315 |
| vendor_mad_deviation | agency_mean_ratio | 0.96564 |

Full per-partition distributions, quantiles, invalid counts and constants are in the protected locked report. Training medians/scales alone fit preprocessing. Same-day and future source information are excluded. Missingness stays explicit. No scenario IDs, split IDs, raw party identifiers or construction flags enter the allowlist. No test-guided feature pruning was performed.
