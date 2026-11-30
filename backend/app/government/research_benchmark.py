"""One-shot controlled benchmark, separate from national operational records.

Construction labels and scenario groups are returned separately for protected storage.
Only observable financial records enter the feature allowlist.
"""

import math
from collections import defaultdict, deque
from datetime import date, timedelta
from typing import Any

import numpy as np

from app.services.forensic_service import digest

BENCHMARK = 'path-research-benchmark-v1'
FEATURE_VERSION = 'research-financial-v1'
FEATURES = (
    'amount_log',
    'invoice_ratio',
    'certified_ratio',
    'approval_ratio',
    'invoice_net_error',
    'allocation_error',
    'unlinked_reversal',
    'prior_reference_seen',
    'hour_sin',
    'hour_cos',
    'outside_approved_hours',
    'vendor_mean_ratio',
    'vendor_median_ratio',
    'vendor_mad_deviation',
    'agency_mean_ratio',
    'payments_7d',
    'payments_30d',
    'payments_90d',
    'payments_180d',
    'payments_365d',
    'cash_30d_log',
    'previous_payment_days',
    'fiscal_position',
)
GROUPS = {
    'basic': ['amount_log', 'hour_sin', 'hour_cos', 'fiscal_position'],
    'ratios': ['invoice_ratio', 'certified_ratio', 'approval_ratio', 'invoice_net_error', 'allocation_error'],
    'history': [
        'vendor_mean_ratio',
        'vendor_median_ratio',
        'vendor_mad_deviation',
        'agency_mean_ratio',
        'payments_7d',
        'payments_30d',
        'payments_90d',
        'payments_180d',
        'payments_365d',
        'cash_30d_log',
        'previous_payment_days',
    ],
    'context': ['unlinked_reversal', 'prior_reference_seen', 'outside_approved_hours'],
    'combined': list(FEATURES),
}
CATEGORIES = (
    'historical_amount',
    'duplicate_settlement',
    'allocation_mismatch',
    'excess_payable',
    'invoice_net_inconsistency',
    'unlinked_reversal',
    'payment_frequency',
    'excess_certified',
    'outside_approved_hours',
)


def construct(
    source: list[dict[str, Any]], seed: int = 20261129, benchmark_id: str = BENCHMARK
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    if len(source) < 100:
        raise ValueError('At least 100 source-context records are required')
    rng = np.random.default_rng(seed)
    records: list[dict[str, Any]] = []
    labels: list[dict[str, Any]] = []
    config: dict[str, Any] = {
        'id': benchmark_id,
        'seed': seed,
        'version': 1,
        'categories': CATEGORIES,
        'normal_counts': [2500, 1800, 3000],
        'hard_negative_counts': [250, 180, 300],
        'positive_groups_per_category': [6, 24, 24],
        'cutoffs': ['2021-03-31', '2023-03-31', '2026-11-26'],
    }
    for split, year, normal_count, hard_count, groups in zip(
        ('train', 'validation', 'test'),
        (2017, 2022, 2025),
        config['normal_counts'],
        config['hard_negative_counts'],
        config['positive_groups_per_category'],
        strict=True,
    ):

        def make(
            group: str,
            day: int,
            source_index: int,
            amount_factor: float = 1.0,
            hard: bool = False,
            split: str = split,
            year: int = year,
        ) -> dict[str, Any]:
            context = source[source_index % len(source)]
            identity = (
                f'RS-{split}-{len(records):06}'
                if benchmark_id == BENCHMARK
                else f'RS2-{split}-{len(records):06}'
            )
            amount = max(
                1000, round(abs(context['amount_paise']) * float(rng.lognormal(0, 0.25)) * amount_factor)
            )
            when = (date(year, 1, 1) + timedelta(days=day)).isoformat()
            contractor = context.get('contractor_id', f'RESEARCH-CON-{source_index % 100}')
            row = {
                'id': identity,
                'benchmark_id': benchmark_id,
                'split': split,
                'group_id': group,
                'dataset_id': context.get('scope_dataset_id', context['dataset_id']),
                'source_transaction_id': context['id'],
                'source_dataset_id': context['dataset_id'],
                'effective_from': when,
                'recorded_at': when,
                'contractor_id': contractor,
                'agency_id': context.get('agency_id', 'UNKNOWN'),
                'project_id': context.get('project_id', 'UNKNOWN'),
                'invoice_id': 'RS-INV-' + identity,
                'payment_reference': 'RS-PAY-' + identity,
                'transaction_type': 'final_expenditure',
                'amount_paise': amount,
                'hour': int(rng.integers(9, 19)),
                'invoice': {
                    'gross_paise': amount * 3,
                    'deductions_paise': amount // 10,
                    'net_paise': amount * 3 - amount // 10,
                },
                'measurement': {'certified_paise': amount * 3},
                'approval': {
                    'limit_paise': amount * 3,
                    'hour_from': 9,
                    'hour_to': 18,
                    'reference': 'RS-APP-' + identity,
                    'effective_from': when,
                    'recorded_at': when,
                },
                'allocations': [{'amount_paise': amount, 'payment_reference': 'RS-PAY-' + identity}],
                'construction_provenance': (
                    'controlled synthetic copy of source context; not an operational payment'
                ),
            }
            if hard:
                # Documented unusual but valid financial approvals, not a target flag in the feature vector.
                row['hour'] = 2
                row['approval'].update(hour_from=0, hour_to=23, reference='RS-EMERGENCY-' + identity)
            return row

        for index in range(normal_count + hard_count):
            hard = index >= normal_count
            group = digest([benchmark_id, split, 'control', index, seed])[:24]
            row = make(
                group, int(rng.integers(0, 300)), int(rng.integers(0, len(source))), 4 if hard else 1, hard
            )
            records.append(row)
            labels.append(
                {
                    'benchmark_id': benchmark_id,
                    'entity_id': row['id'],
                    'group_id': group,
                    'split': split,
                    'label': 0,
                    'category': 'documented_unusual' if hard else 'constructed_consistent',
                    'difficulty': 'hard_negative' if hard else 'control',
                    'basis': (
                        'Explicit constructed arithmetic/approval consistency; '
                        'not verified real-world normality'
                    ),
                }
            )
        for category_index, category in enumerate(CATEGORIES):
            for index in range(groups):
                group = digest([benchmark_id, split, category, index, seed])[:24]
                difficulty = index % 4
                factor = (1.1, 1.5, 3.0, 8.0)[difficulty]
                day = int(rng.integers(4, 300))
                row = make(group, day, (category_index * 97 + index * 7) % len(source))
                if category == 'historical_amount':
                    row = make(group, day, (category_index * 97 + index * 7) % len(source), factor)
                elif category == 'duplicate_settlement':
                    first = make(group, day - 1, (category_index * 97 + index * 7) % len(source))
                    records.append(first)
                    labels.append(
                        {
                            'benchmark_id': benchmark_id,
                            'entity_id': first['id'],
                            'group_id': group,
                            'split': split,
                            'label': 0,
                            'category': 'duplicate_precursor',
                            'difficulty': 'context',
                        }
                    )
                    row = make(group, day, (category_index * 97 + index * 7) % len(source))
                    row['payment_reference'] = first['payment_reference']
                    row['invoice_id'] = first['invoice_id']
                elif category == 'allocation_mismatch':
                    row['allocations'][0]['amount_paise'] = round(row['amount_paise'] * factor)
                elif category == 'excess_payable':
                    row['invoice']['net_paise'] = max(1, round(row['amount_paise'] / factor))
                elif category == 'invoice_net_inconsistency':
                    row['invoice']['deductions_paise'] += round(row['amount_paise'] * (factor - 1))
                elif category == 'unlinked_reversal':
                    row.update(transaction_type='reversal', amount_paise=-row['amount_paise'])
                elif category == 'payment_frequency':
                    for offset in (3, 2, 1):
                        prior = make(group, day - offset, (category_index * 97 + index * 7) % len(source))
                        records.append(prior)
                        labels.append(
                            {
                                'benchmark_id': benchmark_id,
                                'entity_id': prior['id'],
                                'group_id': group,
                                'split': split,
                                'label': 1,
                                'category': category,
                                'difficulty': str(difficulty),
                            }
                        )
                    row = make(group, day, (category_index * 97 + index * 7) % len(source))
                elif category == 'excess_certified':
                    row['measurement']['certified_paise'] = max(1, round(row['amount_paise'] / factor))
                elif category == 'outside_approved_hours':
                    row['hour'] = 2
                records.append(row)
                labels.append(
                    {
                        'benchmark_id': benchmark_id,
                        'entity_id': row['id'],
                        'group_id': group,
                        'split': split,
                        'label': 1,
                        'category': category,
                        'difficulty': str(difficulty),
                        'basis': 'Controlled synthetic review condition, not fraud',
                    }
                )
    assert len({row['id'] for row in records}) == len(records)
    assert {row['entity_id'] for row in labels} == {row['id'] for row in records}
    manifest = config | {
        'source_dataset_id': source[0]['dataset_id'],
        'dataset_id': source[0].get('scope_dataset_id', source[0]['dataset_id']),
        'configuration_checksum': digest(config),
        'feature_schema_checksum': digest(FEATURES),
        'records_checksum': digest(sorted(records, key=lambda row: row['id'])),
        'label_checksum': digest(sorted(labels, key=lambda row: row['entity_id'])),
        'status': 'staged',
        'locked_holdout': {
            'split': 'test',
            'ids_checksum': digest(sorted(row['id'] for row in records if row['split'] == 'test')),
        },
        'notice': 'New controlled research cohort; not representative real-world prevalence or fraud truth',
    }
    return records, labels, manifest


def extract(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    histories: dict[str, deque[tuple[str, int]]] = defaultdict(deque)
    vendor_totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    agency_totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    references: set[str] = set()
    rows = []
    pending: list[dict[str, Any]] = []
    day = ''
    for record in sorted(records, key=lambda row: (row['effective_from'], row['id'])):
        if record['effective_from'] != day:
            for previous in pending:
                amount = abs(previous['amount_paise'])
                histories[previous['contractor_id']].append((previous['effective_from'], amount))
                for totals, identity in [
                    (vendor_totals, previous['contractor_id']),
                    (agency_totals, previous['agency_id']),
                ]:
                    totals[identity][0] += amount
                    totals[identity][1] += 1
                references.add(previous['payment_reference'])
            pending.clear()
            day = record['effective_from']
        if record['recorded_at'] > day or record['approval']['recorded_at'] > day:
            raise ValueError('Future source evidence in research observation')
        cutoff = (date.fromisoformat(day) - timedelta(days=365)).isoformat()
        history = histories[record['contractor_id']]
        while history and history[0][0] < cutoff:
            history.popleft()
        amounts = [amount for _, amount in history]
        amount = abs(record['amount_paise'])
        median = float(np.median(amounts)) if amounts else None
        mad = float(np.median(np.abs(np.asarray(amounts) - median))) if median is not None else None
        vtotal, vcount = vendor_totals[record['contractor_id']]
        atotal, acount = agency_totals[record['agency_id']]
        invoice, approval = record['invoice'], record['approval']
        values: dict[str, Any] = {
            'amount_log': math.log1p(amount),
            'invoice_ratio': amount / invoice['net_paise'] if invoice['net_paise'] > 0 else None,
            'certified_ratio': amount / record['measurement']['certified_paise'],
            'approval_ratio': amount / approval['limit_paise'],
            'invoice_net_error': (invoice['gross_paise'] - invoice['deductions_paise'] - invoice['net_paise'])
            / max(amount, 1),
            'allocation_error': (sum(row['amount_paise'] for row in record['allocations']) - amount)
            / max(amount, 1),
            'unlinked_reversal': int(
                record['transaction_type'] == 'reversal' and not record.get('original_transaction_id')
            ),
            'prior_reference_seen': int(record['payment_reference'] in references),
            'hour_sin': math.sin(record['hour'] * math.tau / 24),
            'hour_cos': math.cos(record['hour'] * math.tau / 24),
            'outside_approved_hours': int(not approval['hour_from'] <= record['hour'] <= approval['hour_to']),
            'vendor_mean_ratio': amount * vcount / vtotal if vtotal else None,
            'agency_mean_ratio': amount * acount / atotal if atotal else None,
            'vendor_median_ratio': amount / median if median else None,
            'vendor_mad_deviation': (amount - median) / mad if mad and median is not None else None,
            'previous_payment_days': (date.fromisoformat(day) - date.fromisoformat(history[-1][0])).days
            if history
            else None,
            'fiscal_position': (date.fromisoformat(day).month - 4) % 12,
        }
        for days in (7, 30, 90, 180, 365):
            since = (date.fromisoformat(day) - timedelta(days=days)).isoformat()
            window = [value for when, value in history if when >= since]
            values[f'payments_{days}d'] = len(window)
            if days == 30:
                values['cash_30d_log'] = math.log1p(sum(window))
        content = {
            'dataset_id': record['dataset_id'],
            'benchmark_id': record.get('benchmark_id', BENCHMARK),
            'entity_type': 'transactions',
            'entity_id': record['id'],
            'observation_date': day,
            'known_as_of': day,
            'feature_version': FEATURE_VERSION,
            'values': values,
            'missing_features': [key for key in FEATURES if values.get(key) is None],
            'context': {key: record[key] for key in ('contractor_id', 'agency_id', 'project_id')},
            'source_lineage': [{'kind': 'research-record', 'id': record['id']}],
            'partition': record['split'],
            'group_id': record['group_id'],
        }
        content['id'] = digest(content)
        rows.append(content)
        pending.append(record)
    return rows
