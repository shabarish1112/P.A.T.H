"""Independent accounting functions and canonical payment allocation analytics."""

from datetime import date
from decimal import Decimal
from typing import Any

from app.government.finance import FinancialIntelligence, ratio

AGE_BUCKETS = (
    'not_yet_due',
    '1_30_days',
    '31_60_days',
    '61_90_days',
    '91_180_days',
    '181_365_days',
    'over_365_days',
    'due_date_unavailable',
)


def ageing_bucket(due_date: str | None, as_of: date) -> str:
    if not due_date:
        return 'due_date_unavailable'
    days = (as_of - date.fromisoformat(due_date)).days
    for threshold, label in [
        (0, AGE_BUCKETS[0]),
        (30, AGE_BUCKETS[1]),
        (60, AGE_BUCKETS[2]),
        (90, AGE_BUCKETS[3]),
        (180, AGE_BUCKETS[4]),
        (365, AGE_BUCKETS[5]),
    ]:
        if days <= threshold:
            return label
    return AGE_BUCKETS[6]


def concentration(values: list[int]) -> dict[str, Any]:
    values = sorted((value for value in values if value > 0), reverse=True)
    total = sum(values)
    return {
        'denominator_paise': total,
        'top_one_share': ratio(sum(values[:1]), total),
        'top_five_share': ratio(sum(values[:5]), total),
        'top_ten_share': ratio(sum(values[:10]), total),
        'hhi_0_10000': float(sum((Decimal(value) / total) ** 2 for value in values) * 10000)
        if total
        else None,
        'interpretation': 'Observed financial concentration; not a regulatory or misconduct finding',
    }


def invoice_balance(net_paise: int, allocations: list[int]) -> dict[str, int]:
    settled = sum(allocations)
    return {
        'net_paise': net_paise,
        'settled_paise': settled,
        'outstanding_paise': max(net_paise - settled, 0),
        'overpaid_paise': max(settled - net_paise, 0),
    }


def earned_value(project: dict[str, Any]) -> dict[str, Any]:
    required = (
        'planned_value_paise',
        'earned_value_paise',
        'actual_cost_paise',
        'cost_baseline_id',
        'certified_progress_id',
        'actual_cost_reference',
    )
    if any(project.get(field) is None for field in required):
        return {
            'status': 'unavailable',
            'reason': 'Cost baseline, certified progress and actual-cost evidence are required',
        }
    pv, ev, ac = (project[field] for field in required[:3])
    if any(not isinstance(value, int) or isinstance(value, bool) or value < 0 for value in (pv, ev, ac)):
        return {'status': 'unavailable', 'reason': 'Earned value inputs must be nonnegative integer paise'}
    return {
        'status': 'available',
        'planned_value_paise': pv,
        'earned_value_paise': ev,
        'actual_cost_paise': ac,
        'cost_variance_paise': ev - ac,
        'schedule_variance_paise': ev - pv,
        'cost_performance_index': ratio(ev, ac),
        'schedule_performance_index': ratio(ev, pv),
        'evidence': {field: project[field] for field in required[3:]},
    }


def invoice_pipeline(service: FinancialIntelligence) -> list[dict[str, Any]]:
    dataset = service.dataset_id
    day = service.cutoff.isoformat()
    known = service.filters.known_as_of
    conditions: list[dict[str, Any]] = [
        {'$eq': ['$$a.dataset_id', dataset]},
        {'$lte': ['$$a.effective_from', day]},
    ]
    payments: list[dict[str, Any]] = [
        {'$eq': ['$$p.dataset_id', dataset]},
        {'$eq': ['$$p.status', 'settled']},
        {'$lte': ['$$p.effective_from', day]},
    ]
    if known:
        conditions.append({'$lte': ['$$a.recorded_at', known.isoformat()]})
        payments.append({'$lte': ['$$p.recorded_at', known.isoformat()]})
    if service.materialization and service.materialization.get('invoice_ready'):
        query = service.scope('invoices') | {'_build_id': service.materialization['build_id']}
        conditions += [
            {'$eq': ['$$a.payment_status', 'settled']},
            {'$lte': ['$$a.payment_effective_from', day]},
        ]
        if known:
            conditions.append({'$lte': ['$$a.payment_recorded_at', known.isoformat()]})
        return [
            {'$match': query},
            {
                '$set': {
                    '_a': {'$filter': {'input': '$_allocations', 'as': 'a', 'cond': {'$and': conditions}}}
                }
            },
            {'$set': {'settled_paise': {'$sum': '$_a.amount_paise'}}},
            {
                '$set': {
                    'outstanding_paise': {'$max': [0, {'$subtract': ['$net_paise', '$settled_paise']}]},
                    'overpaid_paise': {'$max': [0, {'$subtract': ['$settled_paise', '$net_paise']}]},
                }
            },
        ]
    return [
        {'$match': service.scope('invoices')},
        {
            '$lookup': {
                'from': 'ecosystem_payment_allocations',
                'localField': 'id',
                'foreignField': 'invoice_id',
                'as': '_a',
            }
        },
        {'$set': {'_a': {'$filter': {'input': '$_a', 'as': 'a', 'cond': {'$and': conditions}}}}},
        {'$unwind': {'path': '$_a', 'preserveNullAndEmptyArrays': True}},
        {
            '$lookup': {
                'from': 'ecosystem_payments',
                'localField': '_a.payment_id',
                'foreignField': 'id',
                'as': '_p',
            }
        },
        {'$set': {'_p': {'$filter': {'input': '$_p', 'as': 'p', 'cond': {'$and': payments}}}}},
        {
            '$group': {
                '_id': '$id',
                'record': {'$first': '$$ROOT'},
                'settled': {
                    '$sum': {
                        '$cond': [{'$gt': [{'$size': '$_p'}, 0]}, {'$ifNull': ['$_a.amount_paise', 0]}, 0]
                    }
                },
            }
        },
        {'$set': {'record.settled_paise': '$settled'}},
        {'$replaceRoot': {'newRoot': '$record'}},
        {
            '$set': {
                'outstanding_paise': {'$max': [0, {'$subtract': ['$net_paise', '$settled_paise']}]},
                'overpaid_paise': {'$max': [0, {'$subtract': ['$settled_paise', '$net_paise']}]},
            }
        },
    ]


def payment_analysis(service: FinancialIntelligence) -> dict[str, Any]:
    collection = (
        service.db.intelligence_invoices
        if service.materialization and service.materialization.get('invoice_ready')
        else service.db.ecosystem_invoices
    )
    totals = {
        '$group': {
            '_id': None,
            'invoice_count': {'$sum': 1},
            'gross_invoice_paise': {'$sum': '$gross_paise'},
            'deductions_paise': {'$sum': '$deductions_paise'},
            'net_payable_paise': {'$sum': '$net_paise'},
            'settled_paise': {'$sum': '$settled_paise'},
            'outstanding_paise': {'$sum': '$outstanding_paise'},
            'overpaid_paise': {'$sum': '$overpaid_paise'},
        }
    }
    ageing = {
        '$group': {
            '_id': '$due_date',
            'outstanding_paise': {'$sum': '$outstanding_paise'},
            'invoices': {'$sum': {'$cond': [{'$gt': ['$outstanding_paise', 0]}, 1, 0]}},
        }
    }
    result = list(
        collection.aggregate(
            invoice_pipeline(service)
            + [
                {'$facet': {'metrics': [totals], 'ageing': [ageing]}},
            ]
        )
    )[0]
    metrics = result['metrics'][0] if result['metrics'] else {}
    metrics.pop('_id', None)
    buckets = {key: {'outstanding_paise': 0, 'invoices': 0} for key in AGE_BUCKETS}
    for group in result['ageing']:
        bucket = ageing_bucket(group['_id'], service.cutoff)
        buckets[bucket]['outstanding_paise'] += group['outstanding_paise']
        buckets[bucket]['invoices'] += group['invoices']
    # Only bounded evidence is materialized; national totals are aggregated inside MongoDB.
    pipeline = invoice_pipeline(service)
    early_page: list[dict[str, Any]] = []
    if service.filters.after:
        early_page.append({'$match': {'id': {'$gt': service.filters.after}}})
    early_page += [{'$sort': {'id': 1}}, {'$limit': service.filters.limit + 1}]
    pipeline[1:1] = early_page
    pipeline += [
        {'$sort': {'id': 1}},
        {'$limit': service.filters.limit + 1},
        {'$project': {'_id': 0, '_a': 0, '_p': 0, '_allocations': 0, '_build_id': 0}},
    ]
    evidence = list(collection.aggregate(pipeline))
    for row in evidence:
        row['ageing_bucket'] = ageing_bucket(row.get('due_date'), service.cutoff)
    return {
        'metrics': metrics,
        'ageing': buckets,
        'items': evidence[: service.filters.limit],
        'next_cursor': evidence[service.filters.limit - 1]['id']
        if len(evidence) > service.filters.limit
        else None,
        'ageing_basis': (
            'As-of balance of invoices effective in scope. Missing contractual due dates are not overdue.'
        ),
        'missing_metrics': [
            'approval_duration',
            'contractual_delay',
            'retention_release',
            'advance_recovery',
        ],
    }


def financial_ratios(statement: dict[str, Any], previous: dict[str, Any] | None = None) -> dict[str, Any]:
    previous = previous or {}
    assets = statement.get('assets_paise')
    equity = statement.get('equity_paise')
    prior_assets = previous.get('assets_paise')
    prior_equity = previous.get('equity_paise')
    average_assets = (assets + prior_assets) if assets is not None and prior_assets is not None else None
    average_equity = (equity + prior_equity) if equity is not None and prior_equity is not None else None
    profit = statement.get('profit_paise')
    return {
        'net_profit_margin': ratio(profit, statement.get('revenue_paise')),
        'gross_profit_margin': ratio(statement.get('gross_profit_paise'), statement.get('revenue_paise')),
        'current_ratio': ratio(
            statement.get('current_assets_paise'), statement.get('current_liabilities_paise')
        ),
        'debt_to_equity': ratio(statement.get('loans_paise'), equity),
        'return_on_average_assets': ratio(profit * 2 if profit is not None else None, average_assets),
        'return_on_average_equity': ratio(profit * 2 if profit is not None else None, average_equity),
        'government_revenue_dependency': ratio(
            statement.get('government_revenue_paise'), statement.get('revenue_paise')
        ),
        'basis': 'Annual statement; ROA/ROE require the previous statement. Missing inputs remain null.',
    }
