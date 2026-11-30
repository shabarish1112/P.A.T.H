"""Batched historical features with separate schemas per analytical grain."""

import hashlib
import heapq
import json
import math
from collections import defaultdict, deque
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import numpy as np
from pymongo.database import Database

from app.government.accounting import financial_ratios, payment_analysis
from app.government.analysis import procurement
from app.government.finance import FinancialIntelligence, ratio
from app.schemas.forensics import ResearchRun
from app.schemas.intelligence import FinancialFilters

VERSION = 'forensic-pit-v1'
COMMON = ('cash_log', 'payment_count', 'return_share', 'award_log', 'top_contractor_share', 'unpaid_share')
SCHEMAS = {
    'transactions': (
        'amount_log',
        'vendor_mean_ratio',
        'vendor_median_365d_ratio',
        'agency_mean_ratio',
        'vendor_volatility_365d',
        'previous_payment_days',
        'invoice_ratio',
        'contract_ratio',
        'certified_ratio',
        'duplicate_reference',
        'month',
        'fiscal_position',
        'payments_7d',
        'payments_30d',
        'payments_90d',
        'payments_180d',
        'payments_365d',
        'cash_7d_log',
        'cash_30d_log',
        'cash_90d_log',
        'cash_180d_log',
        'cash_365d_log',
        'frequency_acceleration',
        'payment_growth',
        'refunds_365d',
        'reversals_365d',
    ),
    'contractors': COMMON
    + (
        'revenue_log',
        'revenue_growth',
        'profit_margin',
        'current_ratio',
        'debt_equity',
        'equity_log',
        'bid_success',
        'project_count',
    ),
    'projects': COMMON + ('budget_utilization', 'certified_log', 'days_overdue', 'physical_progress'),
    'agencies': COMMON + ('budget_utilization', 'single_bid_share', 'mean_bids', 'project_count'),
    'invoices': ('gross_log', 'deduction_share', 'net_consistency', 'outstanding_share', 'days_overdue'),
    'contracts': COMMON + ('award_certified_ratio', 'award_budget_ratio', 'duration_days'),
    'relationships': (
        'contract_count',
        'agency_count',
        'project_count',
        'owner_count',
        'award_log',
        'top_agency_share',
    ),
}
COLLECTIONS = {
    'transactions': 'financial_transactions',
    'invoices': 'invoices',
    'contracts': 'contracts',
    'contractors': 'contractors',
    'projects': 'projects',
    'agencies': 'government_organizations',
    'relationships': 'contractors',
}


def partition(day: str, config: ResearchRun) -> str:
    if day <= config.train_through.isoformat():
        return 'train'
    return 'validation' if day <= config.validation_through.isoformat() else 'test'


def known_scope(dataset: str, cutoff: str) -> dict[str, Any]:
    return {'dataset_id': dataset, 'effective_from': {'$lte': cutoff}, 'recorded_at': {'$lte': cutoff}}


def snapshot(
    dataset: str,
    grain: str,
    entity: dict[str, Any],
    day: str,
    values: dict[str, Any],
    lineage: list[dict[str, str]],
) -> dict[str, Any]:
    allowed = {name: values.get(name) for name in SCHEMAS[grain]}
    content = {
        'dataset_id': dataset,
        'dataset_version': dataset,
        'entity_type': grain,
        'entity_id': entity['id'],
        'observation_date': day,
        'known_as_of': day,
        'feature_version': VERSION,
        'calculation_version': VERSION,
        'values': allowed,
        'missing_features': [key for key, value in allowed.items() if value is None],
        'source_lineage': lineage,
        'context': {
            key: entity[key]
            for key in (
                'contractor_id',
                'agency_id',
                'project_id',
                'contract_id',
                'invoice_id',
                'state_id',
                'district_id',
                'department_id',
            )
            if key in entity
        },
    }
    if grain in ('contractors', 'relationships'):
        content['context']['contractor_id'] = entity['id']
    elif grain == 'agencies':
        content['context']['agency_id'] = entity['id']
    elif grain == 'projects':
        content['context']['project_id'] = entity['id']
    content['id'] = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
    return content | {'calculated_at': datetime.now(UTC).isoformat()}


def choose_transactions(service: FinancialIntelligence, config: ResearchRun) -> dict[str, dict[str, Any]]:
    """Hash-reservoir sampling per chronological split, without labels or row-order bias."""
    heaps: dict[str, list[tuple[int, str, dict[str, Any]]]] = defaultdict(list)
    capacity = config.max_rows // 3
    query = known_scope(service.dataset_id, config.test_through.isoformat())
    fields = {
        '_id': 0,
        **dict.fromkeys(
            [
                'id',
                'effective_from',
                'recorded_at',
                'contractor_id',
                'agency_id',
                'project_id',
                'contract_id',
                'invoice_id',
                'measurement_id',
                'payment_id',
                'state_id',
                'district_id',
                'department_id',
                'amount_paise',
                'transaction_type',
            ],
            1,
        ),
    }
    for entity in service.db.ecosystem_financial_transactions.find(query, fields).batch_size(1000):
        if entity['recorded_at'] > entity['effective_from']:
            continue
        group = partition(entity['effective_from'], config)
        key = int(hashlib.sha256(f'{config.seed}:{entity["id"]}'.encode()).hexdigest(), 16)
        heap = heaps[group]
        entry = (-key, entity['id'], entity)
        if len(heap) < capacity:
            heapq.heappush(heap, entry)
        elif entry > heap[0]:
            heapq.heapreplace(heap, entry)
    return {entry[1]: entry[2] for heap in heaps.values() for entry in heap}


def transaction_snapshots(
    service: FinancialIntelligence, config: ResearchRun, check: Callable[[], None]
) -> list[dict[str, Any]]:
    selected = choose_transactions(service, config)
    dataset = service.dataset_id
    maps: dict[str, dict[str, Any]] = {}
    for kind, field, amount_fields in [
        ('invoices', 'invoice_id', ['net_paise']),
        ('contracts', 'contract_id', ['approved_paise']),
        ('measurement_entries', 'measurement_id', ['certified_paise']),
    ]:
        ids = list({row[field] for row in selected.values() if row.get(field)})
        maps[kind] = {
            row['id']: row
            for row in service.db[f'ecosystem_{kind}'].find(
                {'dataset_id': dataset, 'id': {'$in': ids}},
                {'_id': 0, 'id': 1, 'effective_from': 1, 'recorded_at': 1, **dict.fromkeys(amount_fields, 1)},
            )
        }
    history: dict[str, deque[tuple[str, int, str]]] = defaultdict(deque)
    means: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    last: dict[str, str] = {}
    references: set[str] = set()
    output = []
    pending: list[dict[str, Any]] = []
    current_day = ''

    def commit() -> None:
        for row in pending:
            kind = row['transaction_type']
            vendor, agency = row.get('contractor_id', ''), row.get('agency_id', '')
            history[vendor].append((row['effective_from'], abs(row['amount_paise']), kind))
            if kind in ('external_payment', 'final_expenditure'):
                for key in ('v:' + vendor, 'a:' + agency):
                    means[key][0] += abs(row['amount_paise'])
                    means[key][1] += 1
                last[vendor] = row['effective_from']
            if row.get('payment_id'):
                references.add(row['payment_id'])
        pending.clear()

    # A projected cursor streams eligible settled cash; no label/scenario fields are selected.
    payment_dates: list[Any] = (
        ['$_payment_recorded_at', '$_payment_effective_from']
        if service.materialization
        else [
            {'$arrayElemAt': ['$_payments.recorded_at', 0]},
            {'$arrayElemAt': ['$_payments.effective_from', 0]},
        ]
    )
    pipeline = service.cash_pipeline() + [
        {'$match': {'$expr': {'$and': [{'$lte': [field, '$effective_from']} for field in payment_dates]}}},
        {'$sort': {'effective_from': 1, 'id': 1}},
        {
            '$project': {
                '_id': 0,
                **dict.fromkeys(
                    [
                        'id',
                        'effective_from',
                        'recorded_at',
                        'contractor_id',
                        'agency_id',
                        'amount_paise',
                        'transaction_type',
                        'payment_id',
                    ],
                    1,
                ),
            }
        },
    ]
    for index, row in enumerate(service.cash_collection.aggregate(pipeline, allowDiskUse=True)):
        if index % 1000 == 0:
            check()
        day = row['effective_from']
        if row.get('recorded_at', day) > day:
            continue
        if day != current_day:
            commit()
            current_day = day
        vendor = row.get('contractor_id', '')
        cutoff = (date.fromisoformat(day) - timedelta(days=365)).isoformat()
        while history[vendor] and history[vendor][0][0] < cutoff:
            history[vendor].popleft()
        if row['id'] in selected:
            entity = selected[row['id']]
            outgoing = [
                (d, amount)
                for d, amount, kind in history[vendor]
                if kind in ('external_payment', 'final_expenditure')
            ]
            amounts = [amount for _, amount in outgoing]
            value = abs(entity['amount_paise'])
            vtotal, vcount = means['v:' + vendor]
            atotal, acount = means['a:' + row.get('agency_id', '')]
            values: dict[str, Any] = {
                'amount_log': math.log1p(value),
                'vendor_mean_ratio': ratio(value * vcount, vtotal),
                'agency_mean_ratio': ratio(value * acount, atotal),
                'vendor_median_365d_ratio': (
                    ratio(
                        value * 2,
                        sorted(amounts)[len(amounts) // 2] + sorted(amounts)[(len(amounts) - 1) // 2],
                    )
                    if amounts
                    else None
                ),
                'vendor_volatility_365d': float(np.std(amounts)) if len(amounts) >= 2 else None,
                'previous_payment_days': (date.fromisoformat(day) - date.fromisoformat(last[vendor])).days
                if vendor in last
                else None,
                'duplicate_reference': int(entity.get('payment_id') in references),
                'month': date.fromisoformat(day).month,
                'fiscal_position': (date.fromisoformat(day).month - 4) % 12,
                'refunds_365d': sum(kind == 'refund' for _, _, kind in history[vendor]),
                'reversals_365d': sum(kind == 'reversal' for _, _, kind in history[vendor]),
            }
            lineage = [{'kind': 'transactions', 'id': entity['id']}]
            for kind, field, amount_field, name in [
                ('invoices', 'invoice_id', 'net_paise', 'invoice_ratio'),
                ('contracts', 'contract_id', 'approved_paise', 'contract_ratio'),
                ('measurement_entries', 'measurement_id', 'certified_paise', 'certified_ratio'),
            ]:
                linked = maps[kind].get(entity.get(field) or '')
                if linked and max(linked.get('effective_from', ''), linked.get('recorded_at', '')) <= day:
                    values[name] = ratio(value, linked.get(amount_field))
                    lineage.append(
                        {'kind': {'measurement_entries': 'measurements'}.get(kind, kind), 'id': linked['id']}
                    )
            for days in (7, 30, 90, 180, 365):
                since = (date.fromisoformat(day) - timedelta(days=days)).isoformat()
                window = [amount for d, amount in outgoing if d >= since]
                values[f'payments_{days}d'] = len(window)
                values[f'cash_{days}d_log'] = math.log1p(sum(window))
            values['frequency_acceleration'] = ratio(
                values['payments_30d'] * 5, values['payments_180d'] - values['payments_30d']
            )
            recent = sum(
                amount
                for d, amount in outgoing
                if d >= (date.fromisoformat(day) - timedelta(days=30)).isoformat()
            )
            previous = sum(
                amount
                for d, amount in outgoing
                if (date.fromisoformat(day) - timedelta(days=60)).isoformat()
                <= d
                < (date.fromisoformat(day) - timedelta(days=30)).isoformat()
            )
            values['payment_growth'] = ratio(recent, previous)
            output.append(snapshot(dataset, 'transactions', entity, day, values, lineage))
        pending.append(row)
    return output


def entity_snapshot(
    db: Database[Any], dataset: str, grain: str, entity: dict[str, Any], day: str
) -> dict[str, Any]:
    fields = {
        'contractors': 'contractor_id',
        'relationships': 'contractor_id',
        'projects': 'project_id',
        'agencies': 'agency_id',
        'contracts': 'contract_id',
        'invoices': 'project_id',
    }
    key = fields[grain]
    identity = entity.get('project_id') if grain == 'invoices' else entity['id']
    filters = FinancialFilters(
        **{key: identity}, as_of=date.fromisoformat(day), known_as_of=date.fromisoformat(day), limit=100
    )
    service = FinancialIntelligence(db, filters)
    values: dict[str, Any] = {}
    lineage = [{'kind': grain if grain != 'relationships' else 'contractors', 'id': entity['id']}]
    if grain == 'invoices':
        from app.government.accounting import invoice_pipeline

        pipeline = invoice_pipeline(service)
        pipeline[0] = {'$match': {'$and': [pipeline[0]['$match'], {'id': entity['id']}]}}
        rows = (
            list(db.intelligence_invoices.aggregate(pipeline))
            if service.materialization and service.materialization.get('invoice_ready')
            else list(db.ecosystem_invoices.aggregate(pipeline))
        )
        invoice = rows[0] if rows else {}
        values = {
            'gross_log': math.log1p(max(entity.get('gross_paise', 0), 0)),
            'deduction_share': ratio(entity.get('deductions_paise'), entity.get('gross_paise')),
            'net_consistency': entity.get('gross_paise', 0)
            - entity.get('deductions_paise', 0)
            - entity.get('net_paise', 0),
            'outstanding_share': ratio(invoice.get('outstanding_paise'), entity.get('net_paise')),
            'days_overdue': max((date.fromisoformat(day) - date.fromisoformat(entity['due_date'])).days, 0)
            if entity.get('due_date')
            else None,
        }
    elif grain == 'relationships':
        scope = known_scope(dataset, day) | {'contractor_id': entity['id']}
        contracts = list(
            db.ecosystem_contracts.find(
                scope, {'_id': 0, 'id': 1, 'agency_id': 1, 'project_id': 1, 'approved_paise': 1}
            ).limit(10000)
        )
        amounts: dict[str, int] = defaultdict(int)
        for contract in contracts:
            amounts[contract.get('agency_id', 'unknown')] += contract.get('approved_paise', 0)
        total = sum(amounts.values())
        values = {
            'contract_count': len(contracts),
            'agency_count': len(amounts),
            'project_count': len({r.get('project_id') for r in contracts}),
            'owner_count': db.ecosystem_ownership_relationships.count_documents(scope),
            'award_log': math.log1p(max(total, 0)),
            'top_agency_share': ratio(max(amounts.values(), default=0), total),
        }
    else:
        cash, budget = service.expenditure(), service.budget()
        payments = payment_analysis(service)['metrics']
        proc = procurement(service)['metrics']
        values = {
            'cash_log': math.log1p(max(cash['net_disbursements_paise'], 0)),
            'payment_count': cash['eligible_transactions'],
            'return_share': ratio(
                cash['refunds_paise'] + cash['reversals_paise'], cash['gross_disbursements_paise']
            ),
            'award_log': math.log1p(max(budget.get('awarded_contract_paise') or 0, 0)),
            'top_contractor_share': proc['concentration']['top_one_share'],
            'unpaid_share': ratio(payments.get('outstanding_paise'), payments.get('net_payable_paise')),
            'budget_utilization': ratio(
                budget.get('actual_external_cash_paise'), budget.get('budget_allocation_paise')
            ),
            'certified_log': math.log1p(max(budget.get('certified_work_paise') or 0, 0)),
            'single_bid_share': ratio(proc['single_bid_tenders'], proc['tenders_with_bids']),
            'mean_bids': proc['mean_bidders_per_observed_tender'],
            'project_count': db.ecosystem_projects.count_documents(service.scope('projects')),
        }
        if grain == 'contractors':
            statements = list(
                db.ecosystem_contractor_financials.find(
                    known_scope(dataset, day) | {'contractor_id': entity['id']}, {'_id': 0}
                )
                .sort('effective_from', -1)
                .limit(2)
            )
            if statements:
                current = statements[0]
                previous = statements[1] if len(statements) > 1 else {}
                ratios = financial_ratios(current, previous)
                values.update(
                    revenue_log=math.log1p(max(current.get('revenue_paise', 0), 0)),
                    revenue_growth=ratio(current.get('revenue_paise'), previous.get('revenue_paise')),
                    profit_margin=ratios['net_profit_margin'],
                    current_ratio=ratios['current_ratio'],
                    debt_equity=ratios['debt_to_equity'],
                    equity_log=math.log1p(max(current.get('equity_paise', 0), 0)),
                    bid_success=ratio(proc['successful_awards'], proc['total_bids']),
                )
                lineage.append({'kind': 'financials', 'id': current['id']})
        if grain == 'projects':
            deadline = entity.get('revised_completion_date') or entity.get('original_completion_date')
            values['days_overdue'] = (
                max((date.fromisoformat(day) - date.fromisoformat(deadline)).days, 0) if deadline else None
            )
            values['physical_progress'] = entity.get('physical_progress')
        if grain == 'contracts':
            values['award_certified_ratio'] = ratio(
                entity.get('approved_paise'), budget.get('certified_work_paise')
            )
            values['award_budget_ratio'] = ratio(
                entity.get('approved_paise'), budget.get('budget_allocation_paise')
            )
    return snapshot(dataset, grain, entity, day, values, lineage)


def generate(
    db: Database[Any], dataset: str, config: ResearchRun, check: Callable[[], None]
) -> list[dict[str, Any]]:
    service = FinancialIntelligence(
        db, FinancialFilters(dataset_id=dataset, as_of=config.test_through, known_as_of=config.test_through)
    )
    if config.entity_type == 'transactions':
        rows = transaction_snapshots(service, config, check)
    else:
        if config.max_rows > 3000:
            raise ValueError('Nontransaction jobs are limited to 3000 snapshots')
        rows = []
        for cutoff in (config.train_through, config.validation_through, config.test_through):
            query = known_scope(dataset, cutoff.isoformat())
            if config.entity_type == 'agencies':
                query['organization_type'] = {'$ne': 'department'}
            for entity in (
                db['ecosystem_' + COLLECTIONS[config.entity_type]]
                .find(query, {'_id': 0})
                .sort('id', 1)
                .limit(config.max_rows // 3)
            ):
                check()
                rows.append(entity_snapshot(db, dataset, config.entity_type, entity, cutoff.isoformat()))
    db.forensic_features.create_index([('dataset_id', 1), ('id', 1)], unique=True)
    for row in rows:
        db.forensic_features.update_one(
            {'dataset_id': dataset, 'id': row['id']}, {'$setOnInsert': row}, upsert=True
        )
    return sorted(rows, key=lambda row: (row['observation_date'], row['entity_id']))
