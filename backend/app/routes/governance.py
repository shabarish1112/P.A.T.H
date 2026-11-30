"""Authorized governance operations and bounded historical read APIs."""

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import PlainTextResponse
from pymongo.database import Database

from app.core.security import require_role
from app.government import workflows as service
from app.government.active import selected_dataset
from app.government.history import historical_scope
from app.repositories.base import get_database
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.governance import CaseCreate, CaseTransition, DocumentCreate, DocumentTransition

router = APIRouter(prefix='/v1/governance', tags=['Lifecycle, compliance and documents'])
Reader = Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))]
Writer = Annotated[AuthUser, Depends(require_role(Role.reviewer, Role.admin))]
DB = Annotated[Database[Any], Depends(get_database)]


def dataset(db: Database[Any]) -> str:
    identity = selected_dataset(db)
    if not identity or not db.ecosystem_datasets.find_one({'id': identity, 'status': 'ready'}):
        raise HTTPException(404, 'Select an available government dataset')
    return identity


def list_latest(
    db: Database[Any],
    dataset_id: str,
    kind: str,
    actor: AuthUser,
    limit: int = 25,
    after: str = '',
    as_of: date | None = None,
    known_as_of: date | None = None,
    contractor_id: str = '',
    project_id: str = '',
    agency_id: str = '',
    status: str = '',
    q: str = '',
) -> dict[str, Any]:
    import re

    collection = 'ecosystem_case_versions' if kind == 'cases' else 'ecosystem_document_versions'
    scope = service.visible_scope(db, dataset_id) | historical_scope(as_of, known_as_of)
    if after:
        scope['id'] = {'$gt': after}
    for field, value in {
        'contractor_id': contractor_id,
        'project_id': project_id,
        'agency_id': agency_id,
    }.items():
        if value:
            scope[field] = value
    pipeline: list[dict[str, Any]] = [
        {'$match': scope},
        {'$sort': {'id': 1, 'revision': -1}},
        {'$group': {'_id': '$id', 'record': {'$first': '$$ROOT'}}},
        {'$replaceRoot': {'newRoot': '$record'}},
    ]
    match: dict[str, Any] = {}
    if kind == 'documents' and actor.role == Role.analyst:
        match['access_classification'] = 'public'
    if status:
        match['status'] = status
    if q:
        match['title'] = {'$regex': re.escape(q), '$options': 'i'}
    if match:
        pipeline.append({'$match': match})
    pipeline.extend([{'$sort': {'id': 1}}, {'$limit': limit + 1}, {'$project': {'_id': 0, 'body': 0}}])
    rows = list(db[collection].aggregate(pipeline))
    return {
        'dataset_id': dataset_id,
        'items': rows[:limit],
        'next_cursor': rows[limit - 1]['id'] if len(rows) > limit else None,
    }


@router.get('/{kind}')
def list_records(
    kind: Literal['cases', 'documents'],
    actor: Reader,
    db: DB,
    limit: int = Query(25, ge=1, le=100),
    after: str = Query('', max_length=150),
    as_of: date | None = None,
    known_as_of: date | None = None,
    contractor_id: str = Query('', max_length=100),
    project_id: str = Query('', max_length=100),
    agency_id: str = Query('', max_length=100),
    status: str = Query('', max_length=40),
    q: str = Query('', max_length=100),
) -> dict[str, Any]:
    return list_latest(
        db,
        dataset(db),
        kind,
        actor,
        limit,
        after,
        as_of,
        known_as_of,
        contractor_id,
        project_id,
        agency_id,
        status,
        q,
    )


@router.post('/cases', status_code=201)
def new_case(body: CaseCreate, actor: Writer, db: DB) -> dict[str, Any]:
    return service.create_case(db, dataset(db), actor, body)


@router.post('/documents', status_code=201)
def new_document(body: DocumentCreate, actor: Writer, db: DB) -> dict[str, Any]:
    return service.create_document(db, dataset(db), actor, body)


@router.get('/{kind}/{identity}')
def get_record(
    kind: Literal['cases', 'documents'],
    identity: str,
    actor: Reader,
    db: DB,
    as_of: date | None = None,
    known_as_of: date | None = None,
    revision: int | None = Query(None, ge=1),
) -> dict[str, Any]:
    dataset_id = dataset(db)
    row = service.current(db, dataset_id, kind, identity, as_of, known_as_of)
    service.ensure_access(actor, row)
    if revision is not None:
        collection = 'ecosystem_case_versions' if kind == 'cases' else 'ecosystem_document_versions'
        query = (
            service.visible_scope(db, dataset_id)
            | historical_scope(as_of, known_as_of)
            | {'id': identity, 'revision': revision}
        )
        previous = db[collection].find_one(query, {'_id': 0})
        if not previous:
            raise HTTPException(404, 'Revision unavailable in the selected scope')
        service.ensure_access(actor, previous)
        row = previous
    if kind == 'documents':
        row.pop('body', None)
    return row


@router.get('/{kind}/{identity}/history')
def record_history(
    kind: Literal['cases', 'documents'],
    identity: str,
    actor: Reader,
    db: DB,
    after_revision: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    as_of: date | None = None,
    known_as_of: date | None = None,
) -> dict[str, Any]:
    dataset_id = dataset(db)
    service.ensure_access(actor, service.current(db, dataset_id, kind, identity, as_of, known_as_of))
    collection = 'ecosystem_case_versions' if kind == 'cases' else 'ecosystem_document_versions'
    query = (
        service.visible_scope(db, dataset_id)
        | historical_scope(as_of, known_as_of)
        | {'id': identity, 'revision': {'$gt': after_revision}}
    )
    rows = list(db[collection].find(query, {'_id': 0, 'body': 0}).sort('revision', 1).limit(limit + 1))
    return {
        'items': rows[:limit],
        'next_revision': rows[limit - 1]['revision'] if len(rows) > limit else None,
    }


@router.post('/cases/{identity}/transitions')
def case_action(identity: str, body: CaseTransition, actor: Writer, db: DB) -> dict[str, Any]:
    return service.transition_case(db, dataset(db), actor, identity, body)


@router.post('/documents/{identity}/transitions')
def document_action(identity: str, body: DocumentTransition, actor: Writer, db: DB) -> dict[str, Any]:
    return service.transition_document(db, dataset(db), actor, identity, body)


@router.get('/documents/{identity}/content', response_class=PlainTextResponse)
def document_content(
    identity: str,
    actor: Reader,
    db: DB,
    revision: int | None = Query(None, ge=1),
    download: bool = False,
    as_of: date | None = None,
    known_as_of: date | None = None,
) -> PlainTextResponse:
    dataset_id = dataset(db)
    row = service.current(db, dataset_id, 'documents', identity, as_of, known_as_of)
    service.ensure_access(actor, row)
    if revision is not None:
        query = (
            service.visible_scope(db, dataset_id)
            | historical_scope(as_of, known_as_of)
            | {'id': identity, 'revision': revision}
        )
        previous = db.ecosystem_document_versions.find_one(query, {'_id': 0})
        if not previous:
            raise HTTPException(404, 'Document revision unavailable')
        service.ensure_access(actor, previous)
        row = previous
    text = service.checked_content(row)
    service.audit(db, actor, 'document.download' if download else 'document.preview', identity)
    headers = {'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff'}
    if download:
        headers['Content-Disposition'] = f'attachment; filename="synthetic-document-v{row["revision"]}.txt"'
    return PlainTextResponse(text, headers=headers)


@router.get('/documents/{identity}/preview')
def preview_document(
    identity: str,
    actor: Reader,
    db: DB,
    response: Response,
    revision: int | None = Query(None, ge=1),
    download: bool = False,
    as_of: date | None = None,
    known_as_of: date | None = None,
) -> dict[str, str]:
    content = document_content(identity, actor, db, revision, download, as_of, known_as_of)
    response.headers['Cache-Control'] = 'private, no-store'
    return {'content': bytes(content.body).decode('utf-8')}


@router.get('/contractors/{identity}/lifecycle')
def contractor_lifecycle(
    identity: str,
    actor: Reader,
    db: DB,
    as_of: date | None = None,
    known_as_of: date | None = None,
    compare_to: date | None = None,
) -> dict[str, Any]:
    from app.government.lifecycle import latest_record

    dataset_id = dataset(db)
    service.source_entity(db, dataset_id, 'contractors', identity)

    def snapshot(day: date | None) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for kind in (
            'identity',
            'registration',
            'ownership',
            'address',
            'financial_capacity',
            'capability',
            'equipment',
            'operations',
        ):
            result[kind] = latest_record(db, dataset_id, kind, identity, day, known_as_of)
        registration = result['registration']
        business = result['identity']
        reasons = []
        if not registration or not business:
            reasons.append('Historical registration or business evidence is unavailable')
        else:
            if business['payload']['operational_status'] != 'active':
                reasons.append('Business is not active')
            payload = registration['payload']
            if (
                payload['status'] != 'active'
                or payload['valid_until'] < (day or service.business_today()).isoformat()
            ):
                reasons.append('Registration is not valid on this date')
        return {'states': result, 'eligible_under_simulated_policy': not reasons, 'reasons': reasons}

    current = snapshot(as_of)
    comparison = snapshot(compare_to) if compare_to else None
    return {
        'dataset_id': dataset_id,
        'contractor_id': identity,
        'as_of': as_of,
        'known_as_of': known_as_of,
        'current': current,
        'comparison': comparison,
        'changed_sections': [
            key
            for key, value in current['states'].items()
            if comparison and (value or {}).get('payload') != (comparison['states'][key] or {}).get('payload')
        ],
        'policy_note': 'Illustrative simulation eligibility; not a statutory procurement decision',
    }


@router.get('/cases/dashboard/summary')
def compliance_summary(
    actor: Reader,
    db: DB,
    as_of: date | None = None,
    known_as_of: date | None = None,
) -> dict[str, Any]:
    dataset_id = dataset(db)
    scope = service.visible_scope(db, dataset_id) | historical_scope(None, known_as_of)
    scope['effective_from'] = {'$lte': (as_of or service.business_today()).isoformat()}
    compliance_scope = scope | {'record_type': 'compliance'}
    statuses = list(
        db.ecosystem_lifecycle_records.aggregate(
            [
                {'$match': compliance_scope},
                {'$sort': {'entity_id': 1, 'effective_from': -1, 'revision': -1}},
                {'$group': {'_id': '$entity_id', 'record': {'$first': '$$ROOT'}}},
                {'$group': {'_id': '$record.payload.status', 'count': {'$sum': 1}}},
            ]
        )
    )
    cases = list(
        db.ecosystem_case_versions.aggregate(
            [
                {'$match': scope},
                {'$sort': {'id': 1, 'revision': -1}},
                {'$group': {'_id': '$id', 'record': {'$first': '$$ROOT'}}},
                {'$group': {'_id': '$record.status', 'count': {'$sum': 1}}},
            ]
        )
    )
    return {
        'dataset_id': dataset_id,
        'as_of': as_of,
        'known_as_of': known_as_of,
        'compliance_statuses': {item['_id']: item['count'] for item in statuses},
        'case_statuses': {item['_id']: item['count'] for item in cases},
        'definition': 'Latest known state per compliance requirement or case, not historical event counts',
        'scope_notice': (
            'All contractors in the selected dataset. Geographic and department breakdowns are not applied.'
        ),
    }
