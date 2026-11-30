# Financial metric dictionary

Generated from the canonical registry. Money values use integer paise; unavailable denominators remain unavailable.

## gross_disbursements_paise
- id: gross_disbursements_paise
- display_name: gross disbursements
- definition: Eligible settled external payments before returns
- formula: sum positive external payments
- calculation_version: finance-v1
- source_collections: ['financial_transactions', 'payments']
- source_fields: ['amount_paise', 'transaction_type', 'payment_id', 'status']
- grain: external cash entry
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/transactions with the identical scope

## net_disbursements_paise
- id: net_disbursements_paise
- display_name: net disbursements
- definition: External payments less recorded refunds, recoveries and reversals
- formula: gross - returns
- calculation_version: finance-v1
- source_collections: ['financial_transactions', 'payments']
- source_fields: ['amount_paise', 'transaction_type', 'payment_id', 'status']
- grain: external cash entry
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/transactions with the identical scope

## refunds_paise
- id: refunds_paise
- display_name: refunds
- definition: Recorded settled refunds
- formula: sum absolute refund amounts
- calculation_version: finance-v1
- source_collections: ['financial_transactions', 'payments']
- source_fields: ['amount_paise', 'transaction_type', 'payment_id', 'status']
- grain: external cash entry
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/transactions with the identical scope

## recoveries_paise
- id: recoveries_paise
- display_name: recoveries
- definition: Recorded settled recoveries; excludes case allegations
- formula: sum absolute recovery amounts
- calculation_version: finance-v1
- source_collections: ['financial_transactions', 'payments']
- source_fields: ['amount_paise', 'transaction_type', 'payment_id', 'status']
- grain: external cash entry
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/transactions with the identical scope

## reversals_paise
- id: reversals_paise
- display_name: reversals
- definition: Recorded settled cash reversals
- formula: sum absolute reversal amounts
- calculation_version: finance-v1
- source_collections: ['financial_transactions', 'payments']
- source_fields: ['amount_paise', 'transaction_type', 'payment_id', 'status']
- grain: external cash entry
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/transactions with the identical scope

## internal_transfers_paise
- id: internal_transfers_paise
- display_name: internal transfers
- definition: Funding releases; not independent final expenditure
- formula: sum internal fund releases
- calculation_version: finance-v1
- source_collections: ['fund_releases']
- source_fields: ['amount_paise', 'accounting_type']
- grain: internal release record
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/releases with the identical scope

## budget_allocation_paise
- id: budget_allocation_paise
- display_name: budget allocation
- definition: Recorded project allocations in the selected period
- formula: sum allocation amount
- calculation_version: finance-v1
- source_collections: ['budget_allocations']
- source_fields: ['amount_paise']
- grain: allocation record
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/budgets with the identical scope

## awarded_contract_paise
- id: awarded_contract_paise
- display_name: awarded contract
- definition: Recorded approved awards; not recognized revenue
- formula: sum approved award amount
- calculation_version: finance-v1
- source_collections: ['contracts']
- source_fields: ['approved_paise', 'contractor_id']
- grain: selected award cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/contracts with the identical scope

## certified_work_paise
- id: certified_work_paise
- display_name: certified work
- definition: Work certified in the selected period; not cash cost
- formula: sum certified measurement amount
- calculation_version: finance-v1
- source_collections: ['measurement_entries']
- source_fields: ['certified_paise']
- grain: certified measurement
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/measurements with the identical scope

## net_payable_paise
- id: net_payable_paise
- display_name: net payable
- definition: Net invoice claims recorded in the period
- formula: sum invoice net payable
- calculation_version: finance-v1
- source_collections: ['invoices', 'payment_allocations', 'payments']
- source_fields: ['net_paise', 'invoice_id', 'amount_paise', 'status']
- grain: invoice cohort, allocations counted once
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/payments with the identical scope

## outstanding_certified_paise
- id: outstanding_certified_paise
- display_name: outstanding certified
- definition: Remaining selected invoice claims after known settled allocations
- formula: sum max(invoice net - net eligible allocations, 0)
- calculation_version: finance-v1
- source_collections: ['invoices', 'payment_allocations', 'payments']
- source_fields: ['net_paise', 'invoice_id', 'amount_paise', 'status']
- grain: invoice cohort, allocations counted once
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/payments with the identical scope

## actual_external_cash_paise
- id: actual_external_cash_paise
- display_name: actual external cash
- definition: Net external cash movement
- formula: gross_disbursements - refunds - recoveries - reversals
- calculation_version: finance-v1
- source_collections: ['financial_transactions', 'payments']
- source_fields: ['amount_paise', 'transaction_type', 'payment_id', 'status']
- grain: external cash entry
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/transactions with the identical scope

## fund_release_paise
- id: fund_release_paise
- display_name: fund release
- definition: Recorded internal funding releases
- formula: sum fund release amounts; not final expenditure
- calculation_version: finance-v1
- source_collections: ['fund_releases']
- source_fields: ['amount_paise', 'accounting_type']
- grain: internal release record
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/releases with the identical scope

## cash_utilization_ratio
- id: cash_utilization_ratio
- display_name: cash utilization ratio
- definition: Cash paid relative to recorded allocations
- formula: net external cash / allocation
- calculation_version: finance-v1
- source_collections: ['budget_allocations', 'fund_releases', 'contracts', 'measurement_entries', 'financial_transactions', 'payments']
- source_fields: ['amount_paise', 'approved_paise', 'certified_paise', 'status']
- grain: selected financial cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/budgets with the identical scope

## certified_expenditure_ratio
- id: certified_expenditure_ratio
- display_name: certified expenditure ratio
- definition: Certified work relative to allocation
- formula: certified work / allocation
- calculation_version: finance-v1
- source_collections: ['budget_allocations', 'fund_releases', 'contracts', 'measurement_entries', 'financial_transactions', 'payments']
- source_fields: ['amount_paise', 'approved_paise', 'certified_paise', 'status']
- grain: selected financial cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/budgets with the identical scope

## award_to_allocation_ratio
- id: award_to_allocation_ratio
- display_name: award to allocation ratio
- definition: Approved awards relative to allocation
- formula: approved award value / allocation; not active commitment utilization
- calculation_version: finance-v1
- source_collections: ['budget_allocations', 'fund_releases', 'contracts', 'measurement_entries', 'financial_transactions', 'payments']
- source_fields: ['amount_paise', 'approved_paise', 'certified_paise', 'status']
- grain: selected financial cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/budgets with the identical scope

## fund_release_ratio
- id: fund_release_ratio
- display_name: fund release ratio
- definition: Recorded releases relative to allocations
- formula: fund release amount / allocation
- calculation_version: finance-v1
- source_collections: ['budget_allocations', 'fund_releases', 'contracts', 'measurement_entries', 'financial_transactions', 'payments']
- source_fields: ['amount_paise', 'approved_paise', 'certified_paise', 'status']
- grain: selected financial cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/budgets with the identical scope

## cash_budget_variance_paise
- id: cash_budget_variance_paise
- display_name: cash budget variance
- definition: Cash less comparable allocation
- formula: net external cash - allocation
- calculation_version: finance-v1
- source_collections: ['budget_allocations', 'fund_releases', 'contracts', 'measurement_entries', 'financial_transactions', 'payments']
- source_fields: ['amount_paise', 'approved_paise', 'certified_paise', 'status']
- grain: selected financial cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/budgets with the identical scope

## unspent_released_paise
- id: unspent_released_paise
- display_name: unspent released
- definition: Releases less external cash
- formula: recorded releases - net external cash
- calculation_version: finance-v1
- source_collections: ['budget_allocations', 'fund_releases', 'contracts', 'measurement_entries', 'financial_transactions', 'payments']
- source_fields: ['amount_paise', 'approved_paise', 'certified_paise', 'status']
- grain: selected financial cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/budgets with the identical scope

## net_profit_margin
- id: net_profit_margin
- display_name: net profit margin
- definition: Reported net profit margin
- formula: profit / revenue
- calculation_version: finance-v1
- source_collections: ['contractor_financials']
- source_fields: ['revenue_paise', 'profit_paise', 'gross_profit_paise', 'assets_paise', 'equity_paise', 'current_assets_paise', 'current_liabilities_paise', 'loans_paise', 'government_revenue_paise']
- grain: contractor financial statement and previous period
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/contractors with the identical scope

## gross_profit_margin
- id: gross_profit_margin
- display_name: gross profit margin
- definition: Gross margin where gross-profit evidence exists
- formula: gross profit / revenue
- calculation_version: finance-v1
- source_collections: ['contractor_financials']
- source_fields: ['revenue_paise', 'profit_paise', 'gross_profit_paise', 'assets_paise', 'equity_paise', 'current_assets_paise', 'current_liabilities_paise', 'loans_paise', 'government_revenue_paise']
- grain: contractor financial statement and previous period
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/contractors with the identical scope

## current_ratio
- id: current_ratio
- display_name: current ratio
- definition: Current asset coverage of current liabilities
- formula: current assets / current liabilities
- calculation_version: finance-v1
- source_collections: ['contractor_financials']
- source_fields: ['revenue_paise', 'profit_paise', 'gross_profit_paise', 'assets_paise', 'equity_paise', 'current_assets_paise', 'current_liabilities_paise', 'loans_paise', 'government_revenue_paise']
- grain: contractor financial statement and previous period
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/contractors with the identical scope

## debt_to_equity
- id: debt_to_equity
- display_name: debt to equity
- definition: Loan debt relative to equity
- formula: loans / equity; total liabilities are not substituted for debt
- calculation_version: finance-v1
- source_collections: ['contractor_financials']
- source_fields: ['revenue_paise', 'profit_paise', 'gross_profit_paise', 'assets_paise', 'equity_paise', 'current_assets_paise', 'current_liabilities_paise', 'loans_paise', 'government_revenue_paise']
- grain: contractor financial statement and previous period
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/contractors with the identical scope

## return_on_average_assets
- id: return_on_average_assets
- display_name: return on average assets
- definition: Net profit return on average assets
- formula: profit / ((opening assets + closing assets) / 2)
- calculation_version: finance-v1
- source_collections: ['contractor_financials']
- source_fields: ['revenue_paise', 'profit_paise', 'gross_profit_paise', 'assets_paise', 'equity_paise', 'current_assets_paise', 'current_liabilities_paise', 'loans_paise', 'government_revenue_paise']
- grain: contractor financial statement and previous period
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/contractors with the identical scope

## return_on_average_equity
- id: return_on_average_equity
- display_name: return on average equity
- definition: Net profit return on average equity
- formula: profit / ((opening equity + closing equity) / 2)
- calculation_version: finance-v1
- source_collections: ['contractor_financials']
- source_fields: ['revenue_paise', 'profit_paise', 'gross_profit_paise', 'assets_paise', 'equity_paise', 'current_assets_paise', 'current_liabilities_paise', 'loans_paise', 'government_revenue_paise']
- grain: contractor financial statement and previous period
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/contractors with the identical scope

## government_revenue_dependency
- id: government_revenue_dependency
- display_name: government revenue dependency
- definition: Government share of recognized revenue
- formula: government revenue / total revenue; cash receipts are separate
- calculation_version: finance-v1
- source_collections: ['contractor_financials']
- source_fields: ['revenue_paise', 'profit_paise', 'gross_profit_paise', 'assets_paise', 'equity_paise', 'current_assets_paise', 'current_liabilities_paise', 'loans_paise', 'government_revenue_paise']
- grain: contractor financial statement and previous period
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/contractors with the identical scope

## top_one_share
- id: top_one_share
- display_name: top one share
- definition: Largest contractor share in the selected award cohort
- formula: largest positive award total / total positive awards
- calculation_version: finance-v1
- source_collections: ['contracts']
- source_fields: ['approved_paise', 'contractor_id']
- grain: selected award cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/contracts with the identical scope

## top_five_share
- id: top_five_share
- display_name: top five share
- definition: Top five contractor award share
- formula: sum five largest positive contractor awards / total positive awards
- calculation_version: finance-v1
- source_collections: ['contracts']
- source_fields: ['approved_paise', 'contractor_id']
- grain: selected award cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/contracts with the identical scope

## top_ten_share
- id: top_ten_share
- display_name: top ten share
- definition: Top ten contractor award share
- formula: sum ten largest positive contractor awards / total positive awards
- calculation_version: finance-v1
- source_collections: ['contracts']
- source_fields: ['approved_paise', 'contractor_id']
- grain: selected award cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/contracts with the identical scope

## hhi_0_10000
- id: hhi_0_10000
- display_name: hhi 0 10000
- definition: Observed award concentration on a zero-to-10000 scale
- formula: 10000 * sum(contractor award share squared)
- calculation_version: finance-v1
- source_collections: ['contracts']
- source_fields: ['approved_paise', 'contractor_id']
- grain: selected award cohort
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/contracts with the identical scope

## cost_variance_paise
- id: cost_variance_paise
- display_name: cost variance
- definition: Earned value less actual project cost
- formula: EV - AC; requires baseline/progress/cost evidence
- calculation_version: finance-v1
- source_collections: ['projects']
- source_fields: ['planned_value_paise', 'earned_value_paise', 'actual_cost_paise', 'cost_baseline_id', 'certified_progress_id', 'actual_cost_reference']
- grain: one evidenced project
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/projects with the identical scope

## schedule_variance_paise
- id: schedule_variance_paise
- display_name: schedule variance
- definition: Earned value less planned value
- formula: EV - PV; monetary schedule variance, not days
- calculation_version: finance-v1
- source_collections: ['projects']
- source_fields: ['planned_value_paise', 'earned_value_paise', 'actual_cost_paise', 'cost_baseline_id', 'certified_progress_id', 'actual_cost_reference']
- grain: one evidenced project
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/projects with the identical scope

## cost_performance_index
- id: cost_performance_index
- display_name: cost performance index
- definition: Earned value cost efficiency
- formula: EV / AC; not computed from contractor payments
- calculation_version: finance-v1
- source_collections: ['projects']
- source_fields: ['planned_value_paise', 'earned_value_paise', 'actual_cost_paise', 'cost_baseline_id', 'certified_progress_id', 'actual_cost_reference']
- grain: one evidenced project
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/projects with the identical scope

## schedule_performance_index
- id: schedule_performance_index
- display_name: schedule performance index
- definition: Earned value schedule efficiency
- formula: EV / PV
- calculation_version: finance-v1
- source_collections: ['projects']
- source_fields: ['planned_value_paise', 'earned_value_paise', 'actual_cost_paise', 'cost_baseline_id', 'certified_progress_id', 'actual_cost_reference']
- grain: one evidenced project
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/evidence/projects with the identical scope

## overpaid_paise
- id: overpaid_paise
- display_name: overpaid
- definition: Allocated settled cash above an invoice net claim
- formula: sum max(allocated cash - invoice net payable, 0)
- calculation_version: finance-v1
- source_collections: ['invoices', 'payment_allocations', 'payments']
- source_fields: ['net_paise', 'invoice_id', 'amount_paise', 'status']
- grain: invoice cohort, allocations counted once
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/payments with the identical scope

## outstanding_paise
- id: outstanding_paise
- display_name: outstanding
- definition: Invoice-cohort remaining balances as of the cutoff
- formula: sum max(invoice net payable - known settled allocations, 0)
- calculation_version: finance-v1
- source_collections: ['invoices', 'payment_allocations', 'payments']
- source_fields: ['net_paise', 'invoice_id', 'amount_paise', 'status']
- grain: invoice cohort, allocations counted once
- inclusion: selected dataset, effective period, knowledge cutoff; cash requires settled payment
- exclusion: internal transfers excluded from external cash; failed/pending cash excluded
- date_field: effective_from
- financial_year: April 1 to March 31
- geography: project expenditure geography; historical/current basis explicitly selected
- returns: refund/recovery/reversal types reduce external cash once; never sum payment and ledger copies
- missing_data: unavailable denominators and unsupported source fields return null with reason
- freshness: Immutable dataset read model where published; rebuild explicitly after privileged source corrections
- evidence_query: /api/v1/intelligence/payments with the identical scope
