"""Authenticated, dataset-isolated procurement investigation endpoints."""

import re
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo.database import Database

from app.core.cache import CacheBackend
from app.core.security import require_role
from app.government.active import selected_dataset
from app.government.history import historical_scope
from app.repositories.base import get_database
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.services.audit_service import AuditService
from app.services.dependencies import get_audit_service, get_cache_dependency

router = APIRouter(prefix='/v1/ecosystem', tags=['Government ecosystem'])
Reader = Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))]
KINDS = {
    'contractors': 'contractors',
    'agencies': 'government_organizations',
    'projects': 'projects',
    'tenders': 'tenders',
    'contracts': 'contracts',
    'invoices': 'invoices',
    'transactions': 'financial_transactions',
    'measurements': 'measurement_entries',
    'inspections': 'project_inspections',
    'persons': 'persons',
    'schemes': 'government_schemes',
    'budgets': 'budget_allocations',
    'funds': 'fund_releases',
    'credentials': 'contractor_credentials',
    'financials': 'contractor_financials',
    'ownership': 'ownership_relationships',
    'bids': 'tender_bids',
    'payments': 'payments',
    'timeline': 'contractor_events',
    'lifecycle': 'lifecycle_records',
    'geography': 'geographic_regions',
    'addresses': 'contractor_addresses',
    'locations': 'project_locations',
    'documents': 'documents',
    'departments': 'government_organizations',
    'allocations': 'payment_allocations',
}


def active(db: Database[Any]) -> str:
    dataset_id = selected_dataset(db)
    if not dataset_id or not db.ecosystem_datasets.find_one({'id': dataset_id, 'status': 'ready'}):
        raise HTTPException(404, 'Selected dataset has no government ecosystem registry')
    return dataset_id


@router.get('/quality')
def quality(_: Reader) -> dict[str, Any]:
    db = get_database()
    result = db.ecosystem_datasets.find_one({'id': active(db)}, {'_id': 0})
    if result is None:
        raise HTTPException(404, 'Dataset metadata unavailable')
    return result


@router.get('/search/all')
def search_all(
    _: Reader,
    q: str = Query(min_length=2, max_length=120),
    limit: int = Query(10, ge=1, le=25),
    after: str = Query('', max_length=100),
    as_of: date | None = None,
    known_as_of: date | None = None,
) -> dict[str, Any]:
    db = get_database()
    dataset_id = active(db)
    groups = {}
    for kind, collection in KINDS.items():
        query: dict[str, Any] = {'dataset_id': dataset_id}
        if q.upper().startswith(('SYN-', 'PATH-')):
            query['id'] = {'$regex': '^' + re.escape(q.upper())}
        elif kind in (
            'contractors',
            'agencies',
            'departments',
            'projects',
            'schemes',
            'persons',
            'geography',
        ):
            query['name'] = {'$regex': re.escape(q), '$options': 'i'}
        else:
            continue
        query.update(historical_scope(as_of, known_as_of))
        if after:
            query.setdefault('id', {})['$gt'] = after
        rows = list(
            db[f'ecosystem_{collection}']
            .find(query, {'_id': 0, 'id': 1, 'name': 1})
            .sort('id', 1)
            .limit(limit + 1)
        )
        if rows:
            groups[kind] = {
                'items': rows[:limit],
                'next_cursor': rows[limit - 1]['id'] if len(rows) > limit else None,
            }
    return {'dataset_id': dataset_id, 'groups': groups}


@router.get('/profile/{kind}/{identity}')
def intelligence_profile(
    kind: str,
    identity: str,
    _: Reader,
    request: Request,
    as_of: date | None = None,
    known_as_of: date | None = None,
    financial_year: int | None = Query(None, ge=1900, le=9998),
) -> dict[str, Any]:
    from app.government.profiles import overview

    db = get_database()
    from pydantic import ValidationError

    from app.schemas.intelligence import FinancialFilters

    try:
        filters = FinancialFilters.model_validate(
            {
                key: value
                for key, value in request.query_params.items()
                if key in FinancialFilters.model_fields
            }
        )
    except ValidationError as error:
        raise HTTPException(422, 'Invalid shared financial filter scope') from error
    return overview(db, active(db), kind, identity, as_of, known_as_of, financial_year, filters)


@router.get('/selection/options')
def dataset_options(_: Reader) -> dict[str, Any]:
    db = get_database()
    return {
        'active_dataset_id': selected_dataset(db),
        'items': list(
            db.datasets.find(
                {}, {'_id': 0, 'dataset_id': 1, 'filename': 1, 'source_type': 1, 'status': 1}
            ).limit(100)
        ),
    }


@router.post('/selection/{dataset_id}')
def select_dataset(
    dataset_id: str,
    actor: Annotated[AuthUser, Depends(require_role(Role.admin))],
    cache: Annotated[CacheBackend, Depends(get_cache_dependency)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> dict[str, Any]:
    from app.government.active import activate

    db = get_database()
    audit.record(
        actor,
        'dataset.activation_requested',
        'dataset',
        dataset_id,
        {'previous_dataset_id': selected_dataset(db)},
        None,
    )
    result = activate(db, dataset_id)
    cache.invalidate('analytics:')
    return result


@router.get('/dashboard/summary')
def government_dashboard(
    _: Reader,
    state_id: str = Query('', max_length=100),
    as_of: date | None = None,
    financial_year: int | None = Query(None, ge=1900, le=9998),
) -> dict[str, Any]:
    db = get_database()
    dataset_id = active(db)
    query: dict[str, Any] = {'dataset_id': dataset_id} | historical_scope(
        as_of, financial_year=financial_year
    )
    if state_id:
        query['state_id'] = state_id

    def total(collection: str, field: str) -> int:
        rows = list(
            db[f'ecosystem_{collection}'].aggregate(
                [{'$match': query}, {'$group': {'_id': None, 'amount': {'$sum': f'${field}'}}}]
            )
        )
        return rows[0]['amount'] if rows else 0

    regions = list(
        db.ecosystem_financial_transactions.aggregate(
            [
                {'$match': query},
                {
                    '$group': {
                        '_id': '$state_id',
                        'amount_paise': {'$sum': '$amount_paise'},
                        'transactions': {'$sum': 1},
                    }
                },
                {'$sort': {'amount_paise': -1}},
                {'$limit': 100},
            ]
        )
    )
    names = {
        row['id']: row['name']
        for row in db.ecosystem_geographic_regions.find(
            {'dataset_id': dataset_id, 'entity_type': {'$in': ['state', 'union_territory']}}
        )
    }
    for row in regions:
        row['name'] = names.get(row['_id'], 'Geography unavailable')
    dataset = db.ecosystem_datasets.find_one({'id': dataset_id})
    if dataset is None:
        raise HTTPException(404, 'Dataset metadata unavailable')
    return {
        'dataset_id': dataset_id,
        'cutoff': dataset['manifest']['cutoff'],
        'synthetic': True,
        'metrics': {
            'disbursements_paise': total('financial_transactions', 'amount_paise'),
            'awarded_paise': total('contracts', 'approved_paise'),
            'contractors': db.ecosystem_contractors.count_documents({'dataset_id': dataset_id}),
            'projects': db.ecosystem_projects.count_documents(query),
            'transactions': db.ecosystem_financial_transactions.count_documents(query),
        },
        'regions': regions,
    }


@router.get('/{kind}')
def records(
    kind: str,
    _: Reader,
    request: Request,
    q: str = Query('', max_length=120),
    after: str = Query('', max_length=100),
    limit: int = Query(50, ge=1, le=100),
    as_of: date | None = None,
    known_as_of: date | None = None,
    financial_year: int | None = Query(None, ge=1900, le=9998),
    date_from: date | None = None,
    date_to: date | None = None,
    contractor_id: str = Query('', max_length=100),
    project_id: str = Query('', max_length=100),
    agency_id: str = Query('', max_length=100),
    contract_id: str = Query('', max_length=100),
    invoice_id: str = Query('', max_length=100),
    tender_id: str = Query('', max_length=100),
    department_id: str = Query('', max_length=100),
    state_id: str = Query('', max_length=100),
    district_id: str = Query('', max_length=100),
    payment_id: str = Query('', max_length=100),
) -> dict[str, Any]:
    if kind not in KINDS:
        raise HTTPException(404, 'Unknown registry')
    db = get_database()
    if kind == 'timeline' and (contractor_id or project_id or agency_id):
        from app.government.timeline import lifecycle

        field, identity = (
            ('contractor_id', contractor_id)
            if contractor_id
            else ('project_id', project_id)
            if project_id
            else ('agency_id', agency_id)
        )
        return lifecycle(
            db,
            active(db),
            field,
            identity,
            limit,
            after,
            as_of,
            known_as_of,
            financial_year,
            date_from,
            date_to,
        )
    financial_kinds = {
        'transactions': 'transactions',
        'budgets': 'budgets',
        'funds': 'releases',
        'projects': 'projects',
        'contracts': 'contracts',
        'invoices': 'invoices',
        'payments': 'payments',
        'measurements': 'measurements',
        'bids': 'bids',
        'tenders': 'tenders',
        'inspections': 'inspections',
    }
    if kind in financial_kinds:
        from pydantic import ValidationError

        from app.government.finance import FinancialIntelligence
        from app.schemas.intelligence import FinancialFilters

        try:
            filters = FinancialFilters.model_validate(
                {
                    key: value
                    for key, value in request.query_params.items()
                    if key in FinancialFilters.model_fields
                }
            )
        except ValidationError as error:
            raise HTTPException(422, 'Invalid shared financial filter scope') from error
        if filters.payment_status or filters.transaction_type and kind != 'transactions':
            raise HTTPException(422, 'Cash-specific filters require the financial intelligence workspace')
        query = FinancialIntelligence(db, filters).scope(financial_kinds[kind])
    else:
        query = {'dataset_id': active(db)}
    if kind == 'lifecycle':
        from app.government.workflows import visible_scope

        query.update(visible_scope(db, query['dataset_id']))
    if after:
        query.setdefault('$and', []).append({'id': {'$gt': after}})
    if q:
        query.setdefault('$and', []).append(
            {
                '$or': [
                    {'name': {'$regex': re.escape(q), '$options': 'i'}},
                    {'id': {'$regex': re.escape(q), '$options': 'i'}},
                ]
            }
        )
    if kind not in financial_kinds:
        extra_scope = historical_scope(as_of, known_as_of, financial_year, date_from, date_to)
        if extra_scope:
            query.setdefault('$and', []).extend(extra_scope.get('$and', []))
    for field, value in {
        'contractor_id': contractor_id,
        'project_id': project_id,
        'agency_id': agency_id,
        'contract_id': contract_id,
        'invoice_id': invoice_id,
        'tender_id': tender_id,
        'department_id': department_id,
        'state_id': state_id,
        'district_id': district_id,
        'payment_id': payment_id,
    }.items():
        if value:
            if kind in financial_kinds and field not in ('invoice_id', 'payment_id', 'tender_id'):
                continue
            target = (
                'id'
                if (kind, field)
                in (('invoices', 'invoice_id'), ('payments', 'payment_id'), ('tenders', 'tender_id'))
                else field
            )
            query.setdefault('$and', []).append({target: value})
    rows = list(
        db[f'ecosystem_{KINDS[kind]}'].find(query, {'_id': 0, 'dataset_id': 0}).sort('id', 1).limit(limit + 1)
    )
    notice = None
    if kind not in financial_kinds:
        native = {
            'as_of',
            'known_as_of',
            'financial_year',
            'date_from',
            'date_to',
            'contractor_id',
            'project_id',
            'agency_id',
            'contract_id',
            'invoice_id',
            'tender_id',
            'department_id',
            'state_id',
            'district_id',
            'payment_id',
            'q',
            'after',
            'limit',
            'compare_to',
        }
        unused = set(request.query_params) - native
        if unused:
            notice = (
                'This source registry does not apply these analytical filters: '
                + ', '.join(sorted(unused))
                + '. Financial totals use the shared financial scope.'
            )
    return {
        'items': rows[:limit],
        'next_cursor': rows[limit - 1]['id'] if len(rows) > limit else None,
        'scope_notice': notice,
    }


@router.get('/{kind}/{identity}')
def detail(
    kind: str, identity: str, _: Reader, as_of: date | None = None, known_as_of: date | None = None
) -> dict[str, Any]:
    if kind not in KINDS or len(identity) > 100:
        raise HTTPException(404, 'Unknown registry')
    db = get_database()
    dataset_id = active(db)
    query: dict[str, Any] = {'dataset_id': dataset_id, 'id': identity}
    query.update(historical_scope(as_of, known_as_of))
    if kind == 'lifecycle':
        from app.government.workflows import visible_scope

        query.update(visible_scope(db, dataset_id))
    row = db[f'ecosystem_{KINDS[kind]}'].find_one(query, {'_id': 0, 'dataset_id': 0})
    if row is None and kind == 'persons':
        from app.government.lifecycle import latest_record

        version = latest_record(db, dataset_id, 'person', identity, as_of, known_as_of)
        if version:
            row = version | version['payload']
    if row is None:
        raise HTTPException(404, 'Record unavailable at this date')
    return row
