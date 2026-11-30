"""Evidence-backed analytical modules sharing one financial scope."""

from statistics import median
from typing import Any

from app.government.accounting import concentration, earned_value, financial_ratios, payment_analysis
from app.government.finance import FinancialIntelligence, ratio
from app.government.history import historical_scope
from app.government.lifecycle import latest_record


def procurement(service: FinancialIntelligence) -> dict[str, Any]:
    awards = list(
        service.db.ecosystem_contracts.aggregate(
            [
                {'$match': service.scope('contracts')},
                {
                    '$group': {
                        '_id': '$contractor_id',
                        'amount_paise': {'$sum': '$approved_paise'},
                        'awards': {'$sum': 1},
                    }
                },
                {'$sort': {'amount_paise': -1, '_id': 1}},
            ]
        )
    )
    participation = list(
        service.db.ecosystem_tender_bids.aggregate(
            [
                {'$match': service.scope('bids')},
                {
                    '$group': {
                        '_id': '$tender_id',
                        'bids': {'$sum': 1},
                        'awarded': {'$sum': {'$cond': [{'$eq': ['$status', 'awarded']}, 1, 0]}},
                    }
                },
            ]
        )
    )
    counts = [row['bids'] for row in participation]
    return {
        'metrics': {
            'published_tenders': service.db.ecosystem_tenders.count_documents(service.scope('tenders')),
            'total_bids': sum(counts),
            'tenders_with_bids': len(counts),
            'single_bid_tenders': sum(value == 1 for value in counts),
            'mean_bidders_per_observed_tender': sum(counts) / len(counts) if counts else None,
            'median_bidders_per_observed_tender': median(counts) if counts else None,
            'successful_awards': sum(row['awards'] for row in awards),
            'concentration': concentration([row['amount_paise'] for row in awards]),
        },
        'items': awards[: service.filters.limit],
        'evidence': service.evidence('bids'),
        'interpretation': 'Competition and concentration guide review; neither establishes misconduct.',
        'unavailable': [
            'cancelled_tenders_without_status',
            'approved_amendment_frequency',
            'processing_deadlines',
        ],
    }


def project_performance(service: FinancialIntelligence) -> dict[str, Any]:
    evidence = service.evidence('projects')
    for row in evidence['items']:
        deadline = row.get('revised_completion_date') or row.get('original_completion_date')
        from datetime import date

        row['days_overdue'] = (
            max((service.cutoff - date.fromisoformat(deadline)).days, 0)
            if deadline and not row.get('actual_completion_date')
            else None
        )
        row['earned_value'] = earned_value(row)
    return {
        'metrics': {'projects': service.db.ecosystem_projects.count_documents(service.scope('projects'))},
        **evidence,
        'basis': (
            'Approved revisions take precedence when provided; missing deadlines/progress are unavailable.'
        ),
    }


def contractor_finance(service: FinancialIntelligence) -> dict[str, Any]:
    f = service.filters
    query: dict[str, Any] = {'dataset_id': service.dataset_id} | historical_scope(None, f.known_as_of)
    query['effective_from'] = {'$lte': service.cutoff.isoformat()}
    cohort = service.db.ecosystem_projects.distinct('contractor_id', service.scope('projects', period=False))
    query['contractor_id'] = {'$in': cohort}
    if f.contractor_id:
        query['contractor_id'] = f.contractor_id
    if f.financial_year:
        query['financial_year'] = f'{f.financial_year}-{str(f.financial_year + 1)[-2:]}'
    rows = list(
        service.db.ecosystem_contractor_financials.find(query, {'_id': 0})
        .sort(
            [
                ('contractor_id', 1),
                ('effective_from', -1),
            ]
        )
        .limit(f.limit)
    )
    for row in rows:
        previous = service.db.ecosystem_contractor_financials.find_one(
            {
                'dataset_id': service.dataset_id,
                'contractor_id': row['contractor_id'],
                'effective_from': {'$lt': row['effective_from']},
                **({'recorded_at': {'$lte': f.known_as_of.isoformat()}} if f.known_as_of else {}),
            },
            {'_id': 0},
            sort=[('effective_from', -1)],
        )
        row['ratios'] = financial_ratios(row, previous)
    return {
        'metrics': service.budget(),
        'items': rows,
        'basis': (
            'Historical statements are available at the cutoff; statement FY differs from cash payment date.'
        ),
        'missing': ['bank_guarantee_exposure', 'cohort_normalized_comparison_without_size_baseline'],
    }


def fund_flow(service: FinancialIntelligence) -> dict[str, Any]:
    items = service.evidence('transactions')
    edges = []
    for row in items['items']:
        returning = row['_net_paise'] < 0
        edges.append(
            {
                'id': row['id'],
                'source': row.get('contractor_id') if returning else row.get('agency_id'),
                'destination': row.get('agency_id') if returning else row.get('contractor_id'),
                'category': row.get('transaction_type'),
                'amount_paise': abs(row['_net_paise']),
                'net_cash_effect_paise': row['_net_paise'],
                'currency': 'INR',
                'financial_year': row.get('financial_year'),
                'date': row['effective_from'],
                'project_id': row.get('project_id'),
                'contract_id': row.get('contract_id'),
                'payment_id': row.get('payment_id'),
                'invoice_id': row.get('invoice_id'),
                'evidence_kind': 'transactions',
                'evidence_id': row['id'],
                'limitation': 'No source funding-authority account supplied'
                if not row.get('source_account_id')
                else None,
            }
        )
    internal = [
        {
            'id': row['id'],
            'source': row.get('department_id'),
            'destination': row.get('agency_id'),
            'amount_paise': row['amount_paise'],
            'category': 'internal_transfer',
            'evidence_kind': 'funds',
            'evidence_id': row['id'],
            'project_id': row.get('project_id'),
            'budget_allocation_id': row.get('budget_allocation_id'),
        }
        for row in (
            []
            if service.filters.payment_status or service.filters.transaction_type
            else service.evidence('releases')['items']
        )
    ]
    return {
        'metrics': service.expenditure(),
        'edges': edges,
        'internal_edges': internal,
        'items': items['items'],
        'next_cursor': items['next_cursor'],
        'internal_release_paise': service.total('releases'),
        'basis': (
            'One external ledger edge per settled transaction. Internal '
            'releases are separate, never added to final expenditure.'
        ),
    }


def relationships(service: FinancialIntelligence) -> dict[str, Any]:
    contracts = service.evidence('contracts')
    edges = []
    degree: dict[str, int] = {}
    for row in contracts['items']:
        for kind in ('contractor_id', 'agency_id', 'project_id', 'tender_id'):
            if row.get(kind):
                edges.append(
                    {
                        'source': row['id'],
                        'destination': row[kind],
                        'relationship': kind,
                        'effective_from': row['effective_from'],
                        'recorded_at': row.get('recorded_at'),
                        'value_paise': row['approved_paise'],
                        'evidence_id': row['id'],
                        'verification_status': 'stored_synthetic_relationship',
                    }
                )
                degree[row[kind]] = degree.get(row[kind], 0) + 1
                degree[row['id']] = degree.get(row['id'], 0) + 1
    return {
        'edges': edges,
        'degree_in_this_page': degree,
        'next_cursor': contracts['next_cursor'],
        'basis': 'Bounded observed subgraph. Page degree is not national centrality or proof of misconduct.',
    }


def risk(service: FinancialIntelligence) -> dict[str, Any]:
    from app.schemas.intelligence import RISK_WEIGHTS

    rule_scope = {
        'dataset_id': service.dataset_id,
        'effective_from': {'$lte': service.cutoff.isoformat()},
        'recorded_at': {'$lte': (service.filters.known_as_of or service.cutoff).isoformat()},
    }
    rules = service.db.intelligence_risk_rules.find_one(rule_scope, {'_id': 0}, sort=[('revision', -1)]) or {
        'version': 'research-rules-v1',
        'unpaid_share': 0.25,
        'top_one_share': 0.5,
        'weights': RISK_WEIGHTS,
    }
    payment = payment_analysis(service)['metrics']
    budget = service.budget()
    proc = procurement(service)['metrics']
    indicators = []
    f = service.filters
    registration = None
    if f.contractor_id:
        registration = latest_record(
            service.db, service.dataset_id, 'registration', f.contractor_id, service.cutoff, f.known_as_of
        )
        if registration and registration['payload']['status'] != 'active':
            indicators.append(
                {
                    'dimension': 'compliance_history',
                    'indicator': 'registration_not_active',
                    'evidence_kind': 'lifecycle',
                    'evidence_id': registration['id'],
                    'explanation': (
                        'Registration evidence is not active on the selected date; check renewals.'
                    ),
                }
            )
    unpaid = ratio(payment.get('outstanding_paise'), payment.get('net_payable_paise'))
    if unpaid is not None and unpaid > rules['unpaid_share']:
        indicators.append(
            {
                'dimension': 'payment_reconciliation',
                'indicator': 'unpaid_claim_share',
                'observed_ratio': unpaid,
                'threshold': rules['unpaid_share'],
                'explanation': (
                    'The unpaid share of selected certified claims exceeds the configured threshold; '
                    'check allocations and due dates.'
                ),
            }
        )
    share = proc['concentration']['top_one_share']
    if share is not None and share > rules['top_one_share']:
        indicators.append(
            {
                'dimension': 'agency_concentration',
                'indicator': 'award_concentration',
                'observed_ratio': share,
                'threshold': rules['top_one_share'],
                'explanation': (
                    'One contractor exceeds the configured selected-award share threshold; '
                    'compare procurement context.'
                ),
            }
        )
    from urllib.parse import urlencode

    evidence_scope = urlencode(
        f.model_dump(mode='json', exclude_none=True) | {'dataset_id': service.dataset_id}
    )
    for indicator in indicators:
        kind = 'contracts' if indicator['dimension'] == 'agency_concentration' else 'invoices'
        if indicator['dimension'] == 'compliance_history':
            indicator['evidence_query'] = (
                f'/api/v1/governance/contractors/{f.contractor_id}/lifecycle?'
                + urlencode(
                    {'as_of': service.cutoff.isoformat()}
                    | ({'known_as_of': f.known_as_of.isoformat()} if f.known_as_of else {})
                )
            )
        else:
            indicator['evidence_query'] = f'/api/v1/intelligence/evidence/{kind}?{evidence_scope}'
    available = []
    if payment.get('invoice_count'):
        available.append('payment_reconciliation')
    if share is not None:
        available.append('agency_concentration')
    if registration:
        available.append('compliance_history')
    return {
        'rule_version': rules['version'],
        'rule_revision': rules.get('revision', 0),
        'research_dimension_weights': rules['weights'],
        'overall_score': None,
        'status': 'insufficient_information',
        'indicators': indicators,
        'available_dimensions': available,
        'data_completeness': {'available_dimensions': len(available), 'required_dimensions': 8},
        'basis': (
            'Illustrative review thresholds, not fraud probabilities. Missing '
            'dimensions do not imply low risk.'
        ),
        'supporting_metrics': {'payments': payment, 'budget': budget, 'procurement': proc},
    }
