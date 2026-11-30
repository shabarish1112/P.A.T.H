"""Traceable accounting exceptions; scans never alter source ledger records."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException

from app.government.finance import FinancialIntelligence
from app.government.workflows import audit
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.intelligence import ExceptionReview


def reconcile(service: FinancialIntelligence, actor: AuthUser | None = None) -> dict[str, Any]:
    exceptions = []
    checks = [
        ('invoices', 'invoice_net', {'$subtract': ['$gross_paise', '$deductions_paise']}, '$net_paise'),
        (
            'measurements',
            'certified_quantity',
            {'$multiply': ['$quantity', '$rate_paise']},
            '$certified_paise',
        ),
    ]
    checked: dict[str, int] = {}
    for kind, rule, expected, observed in checks:
        collection = 'invoices' if kind == 'invoices' else 'measurement_entries'
        scope = service.scope(kind)
        checked[kind] = service.db[f'ecosystem_{collection}'].count_documents(scope)
        pipeline = [
            {'$match': scope},
            {'$set': {'_expected': expected, '_observed': observed}},
            {'$match': {'$expr': {'$ne': ['$_expected', '$_observed']}}},
            {'$project': {'_id': 0}},
        ]
        for row in service.db[f'ecosystem_{collection}'].aggregate(pipeline):
            exceptions.append(
                {
                    'category': rule,
                    'source_kind': kind,
                    'source_id': row['id'],
                    'expected_paise': row['_expected'],
                    'observed_paise': row['_observed'],
                    'difference_paise': row['_observed'] - row['_expected'],
                    'severity': 'review',
                }
            )
    scope = {'dataset_id': service.dataset_id, 'effective_from': {'$lte': service.cutoff.isoformat()}}
    cohort = service.db.ecosystem_projects.distinct('contractor_id', service.scope('projects', period=False))
    scope['contractor_id'] = {'$in': cohort}
    if service.filters.contractor_id:
        scope['contractor_id'] = service.filters.contractor_id
    if service.filters.financial_year:
        year = service.filters.financial_year
        scope['financial_year'] = f'{year}-{str(year + 1)[-2:]}'
    if service.filters.known_as_of:
        scope['recorded_at'] = {'$lte': service.filters.known_as_of.isoformat()}
    checked['financial_statements'] = service.db.ecosystem_contractor_financials.count_documents(scope)
    for row in service.db.ecosystem_contractor_financials.find(scope, {'_id': 0}).batch_size(500):
        for name, expected, observed in [
            ('balance_sheet', row['liabilities_paise'] + row['equity_paise'], row['assets_paise']),
            ('profit', row['revenue_paise'] - row['expenses_paise'], row['profit_paise']),
        ]:
            if expected != observed:
                exceptions.append(
                    {
                        'category': name,
                        'source_kind': 'financials',
                        'source_id': row['id'],
                        'expected_paise': expected,
                        'observed_paise': observed,
                        'difference_paise': observed - expected,
                        'severity': 'review',
                    }
                )
    if actor:
        if actor.role not in (Role.reviewer, Role.admin):
            raise HTTPException(403, 'Reconciliation publication requires a reviewer or administrator')
        audit(service.db, actor, 'reconciliation.scan', str(service.dataset_id))
        service.db.intelligence_exceptions.create_index([('dataset_id', 1), ('id', 1)], unique=True)
        for row in exceptions:
            identity = hashlib.sha256(
                json.dumps(
                    [service.dataset_id, row, service.filters.model_dump(mode='json')], sort_keys=True
                ).encode()
            ).hexdigest()
            row.update(
                id=identity,
                dataset_id=service.dataset_id,
                rule_version='reconciliation-v1',
                detected_at=datetime.now(UTC).isoformat(),
                period=service.filters.model_dump(mode='json'),
                status='open',
                revision=1,
            )
            service.db.intelligence_exceptions.update_one(
                {'dataset_id': service.dataset_id, 'id': identity}, {'$setOnInsert': row}, upsert=True
            )
            stored = service.db.intelligence_exceptions.find_one(
                {'dataset_id': service.dataset_id, 'id': identity}, {'_id': 0}
            )
            if stored:
                row.clear()
                row.update(stored)

    return {
        'checked_records': checked,
        'exception_count': len(exceptions),
        'items': exceptions[: service.filters.limit],
        'source_ledger_modified': False,
        'statement_scope_notice': (
            'Statements cover contractors associated with the selected project cohort and fiscal year; '
            'transaction amount and calendar-month filters do not define annual statement amounts.'
        ),
        'unverified_checks': [
            'contract_amendments_without_original_baseline',
            'reversal_original_link',
            'budget_reappropriation',
            'payment_allocations_conservation',
        ],
        'notice': 'Recorded discrepancies require review; synthetic evaluation labels are not queried.',
    }


def review_exception(
    service: FinancialIntelligence, identity: str, body: ExceptionReview, actor: AuthUser
) -> dict[str, Any]:
    if actor.role not in (Role.reviewer, Role.admin):
        raise HTTPException(403, 'Only authorized reviewers may record a reconciliation decision')
    row = service.db.intelligence_exceptions.find_one(
        {'dataset_id': service.dataset_id, 'id': identity}, {'_id': 0}
    )
    if not row:
        raise HTTPException(404, 'Exception unavailable in this dataset')
    if row['revision'] != body.expected_revision:
        raise HTTPException(409, 'Exception changed; refresh before reviewing')
    service.db.intelligence_exception_reviews.create_index(
        [('dataset_id', 1), ('exception_id', 1), ('revision', 1)], unique=True
    )
    audit(service.db, actor, 'reconciliation.review_requested', identity)
    review = {
        'dataset_id': service.dataset_id,
        'exception_id': identity,
        'revision': row['revision'] + 1,
        'status': body.status,
        'note': body.note,
        'actor_id': actor.id,
        'recorded_at': datetime.now(UTC).isoformat(),
    }
    from pymongo.errors import DuplicateKeyError

    try:
        service.db.intelligence_exception_reviews.insert_one(dict(review))
    except DuplicateKeyError as error:
        raise HTTPException(409, 'A concurrent reviewer updated this exception') from error
    service.db.intelligence_exceptions.update_one(
        {'dataset_id': service.dataset_id, 'id': identity, 'revision': body.expected_revision},
        {'$set': {'status': body.status, 'revision': review['revision']}},
    )
    return review
