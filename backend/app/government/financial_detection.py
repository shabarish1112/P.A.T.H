"""Observable accounting checks; missing policy is unavailable, never an invented rule."""

from typing import Any

VERSION = 'financial-rules-v2'
UNAVAILABLE = {
    'retention': 'No contractual retention rate and exemption schedule is supplied.',
    'advance_recovery': 'No approved amortization schedule is supplied.',
    'historical_authority': 'No historical delegation-of-powers matrix is supplied.',
    'duplicate_invoice_reference': (
        'Repeated invoice IDs may be legitimate instalments; independent invoice numbers are unavailable.'
    ),
}


def detect(record: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
    findings = []

    def finding(
        rule: str, expected: Any, observed: Any, evidence: list[dict[str, Any]], limitations: str = ''
    ) -> None:
        findings.append(
            {
                'detector_id': rule,
                'detector_version': VERSION,
                'channel': 'financial_rule',
                'entity_type': 'transactions',
                'entity_id': record['id'],
                'observation_date': record['effective_from'],
                'raw_output': True,
                'normalized_score': None,
                'expected': expected,
                'observed': observed,
                'difference_paise': observed - expected
                if isinstance(expected, int) and isinstance(observed, int)
                else None,
                'evidence': [{'kind': 'transactions', 'id': record['id']}, *evidence],
                'contract_id': record.get('contract_id'),
                'contractor_id': record.get('contractor_id'),
                'project_id': record.get('project_id'),
                'agency_id': record.get('agency_id'),
                'department_id': record.get('department_id'),
                'state_id': record.get('state_id'),
                'historical_context': 'Only sources effective and recorded by the payment observation date.',
                'data_completeness': context.get('completeness', {}),
                'applicable_exceptions': [],
                'limitations': limitations
                or 'Accounting observation requiring review; not confirmed misconduct.',
            }
        )

    invoice = context.get('invoice')
    allocations = context.get('allocations')
    payment = context.get('payment')
    amount = abs(record['amount_paise'])
    if not invoice or not payment:
        finding(
            'missing_financial_source',
            'invoice and payment',
            'missing invoice' if not invoice else 'missing payment',
            [],
        )
    if invoice:
        if all(isinstance(invoice.get(k), int) for k in ('gross_paise', 'deductions_paise', 'net_paise')):
            expected = invoice['gross_paise'] - invoice['deductions_paise']
            if expected != invoice['net_paise']:
                finding(
                    'invoice_arithmetic',
                    expected,
                    invoice['net_paise'],
                    [{'kind': 'invoices', 'id': invoice['id']}],
                )
        if record['transaction_type'] in {'final_expenditure', 'external_payment'}:
            previous = context.get('invoice_paid_before', 0)
            current_excess = max(0, previous + amount - invoice['net_paise'])
            prior_excess = max(0, previous - invoice['net_paise'])
            if current_excess > prior_excess:
                finding(
                    'excess_invoice_payable',
                    max(0, invoice['net_paise'] - previous),
                    amount,
                    [{'kind': 'invoices', 'id': invoice['id']}],
                    'Cumulative known settled outward payments; returns require separate reconciliation.',
                )
    if allocations is not None:
        allocated = sum(row['amount_paise'] for row in allocations)
        if payment and allocated != payment['amount_paise']:
            finding(
                'payment_allocation',
                payment['amount_paise'],
                allocated,
                [{'kind': 'allocations', 'id': row['id']} for row in allocations],
            )
    if context.get('duplicate_payment_id'):
        finding(
            'duplicate_settled_payment_reference',
            'one settled ledger reference',
            'repeated settled reference',
            [{'kind': 'transactions', 'id': context['duplicate_payment_id']}],
            (
                'Duplicate payment reference, not equal amount/vendor similarity; '
                'inspect migration and split-ledger exceptions.'
            ),
        )
    if record['transaction_type'] == 'reversal':
        original = context.get('reversal_original')
        if (
            not original
            or original.get('effective_from', '') > record['effective_from']
            or original.get('contractor_id') != record.get('contractor_id')
            or amount > abs(original.get('amount_paise', 0))
        ):
            finding(
                'invalid_reversal_relationship',
                'earlier linked payment with matching contractor and sufficient amount',
                'missing or inconsistent original link',
                [],
            )
    measurement = context.get('measurement')
    if measurement and invoice and invoice.get('gross_paise', 0) > measurement.get('certified_paise', 0):
        finding(
            'invoice_exceeds_certified',
            measurement['certified_paise'],
            invoice['gross_paise'],
            [{'kind': 'measurements', 'id': measurement['id']}, {'kind': 'invoices', 'id': invoice['id']}],
        )
    contract = context.get('contract')
    if (
        contract
        and context.get('contract_paid_before', 0) + amount > contract.get('approved_paise', 0)
        and record['transaction_type'] in {'final_expenditure', 'external_payment'}
    ):
        finding(
            'contract_value_exceeded',
            max(0, contract['approved_paise'] - context.get('contract_paid_before', 0)),
            amount,
            [{'kind': 'contracts', 'id': contract['id']}],
            (
                'Latest known original contract value only; amendments must be '
                'reviewed before establishing a discrepancy.'
            ),
        )
    return findings
