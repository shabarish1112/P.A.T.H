# Forensic feature dictionary

Schema forensic-pit-v1. Separate grains; missing inputs stay null. Training-only imputation. IDs, labels and generator flags never enter matrices.

## transactions

- amount_log
- vendor_mean_ratio
- vendor_median_365d_ratio
- agency_mean_ratio
- vendor_volatility_365d
- previous_payment_days
- invoice_ratio
- contract_ratio
- certified_ratio
- duplicate_reference
- month
- fiscal_position
- payments_7d
- payments_30d
- payments_90d
- payments_180d
- payments_365d
- cash_7d_log
- cash_30d_log
- cash_90d_log
- cash_180d_log
- cash_365d_log
- frequency_acceleration
- payment_growth
- refunds_365d
- reversals_365d

## contractors

- cash_log
- payment_count
- return_share
- award_log
- top_contractor_share
- unpaid_share
- revenue_log
- revenue_growth
- profit_margin
- current_ratio
- debt_equity
- equity_log
- bid_success
- project_count

## projects

- cash_log
- payment_count
- return_share
- award_log
- top_contractor_share
- unpaid_share
- budget_utilization
- certified_log
- days_overdue
- physical_progress

## agencies

- cash_log
- payment_count
- return_share
- award_log
- top_contractor_share
- unpaid_share
- budget_utilization
- single_bid_share
- mean_bids
- project_count

## invoices

- gross_log
- deduction_share
- net_consistency
- outstanding_share
- days_overdue

## contracts

- cash_log
- payment_count
- return_share
- award_log
- top_contractor_share
- unpaid_share
- award_certified_ratio
- award_budget_ratio
- duration_days

## relationships

- contract_count
- agency_count
- project_count
- owner_count
- award_log
- top_agency_share

## Scope
Transaction history strictly precedes observation date. Counts use settled outgoing cash. Amount logs are log1p of absolute paise. Aggregate entity snapshots are cumulative as-of, not seasonal/peer normalized. Missing deadlines, progress and costs do not become zero.