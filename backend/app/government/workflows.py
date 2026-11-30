"""Append-only cases and synthetic document revisions, scoped to the selected dataset."""

import hashlib
import uuid
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import HTTPException
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.government.history import historical_scope
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.governance import CaseCreate, CaseTransition, DocumentCreate, DocumentTransition

WATERMARK = 'SYNTHETIC DEMONSTRATION — NOT AN OFFICIAL GOVERNMENT DOCUMENT.'
CASE_TRANSITIONS: dict[str, set[str]] = {
    'open': {'assigned'},
    'assigned': {'under_review'},
    'under_review': {'response_requested', 'findings_recorded'},
    'response_requested': {'response_received'},
    'response_received': {'under_review', 'findings_recorded'},
    'findings_recorded': {'corrective_action', 'resolved'},
    'corrective_action': {'resolved'},
    'resolved': {'closed', 'under_review'},
    'closed': {'reopened', 'appealed'},
    'appealed': {'under_review', 'resolved'},
    'reopened': {'assigned', 'under_review'},
}
DOCUMENT_TRANSITIONS: dict[str, set[str]] = {
    'draft': {'submitted', 'archived'},
    'submitted': {'pending_verification', 'rejected'},
    'pending_verification': {'verified', 'rejected'},
    'verified': {'superseded', 'expired', 'archived'},
    'rejected': {'draft', 'archived'},
    'superseded': {'archived'},
    'expired': {'draft', 'archived'},
    'archived': set(),
}
ENTITY_COLLECTIONS = {
    'contractors': 'contractors',
    'agencies': 'government_organizations',
    'departments': 'government_organizations',
    'projects': 'projects',
    'tenders': 'tenders',
    'bids': 'tender_bids',
    'contracts': 'contracts',
    'invoices': 'invoices',
    'payments': 'payments',
    'transactions': 'financial_transactions',
    'credentials': 'contractor_credentials',
    'financials': 'contractor_financials',
    'measurements': 'measurement_entries',
    'inspections': 'project_inspections',
}


def require_writer(actor: AuthUser) -> None:
    if actor.role not in (Role.reviewer, Role.admin):
        raise HTTPException(403, 'A reviewer or administrator is required')


def business_today() -> date:
    return datetime.now(UTC).astimezone(timezone(timedelta(hours=5, minutes=30))).date()


def visible_scope(db: Database[Any], dataset_id: str) -> dict[str, Any]:
    ready = [
        row['name']
        for row in db.ecosystem_enrichment_jobs.find(
            {'dataset_id': dataset_id, 'status': 'ready'}, {'name': 1}
        )
    ]
    return {'dataset_id': dataset_id, '$or': [{'enrichment_name': None}, {'enrichment_name': {'$in': ready}}]}


def initialize_workflows(db: Database[Any]) -> None:
    for collection in ('ecosystem_case_versions', 'ecosystem_document_versions'):
        db[collection].create_index([('dataset_id', 1), ('id', 1), ('revision', 1)], unique=True)
        for field in ('contractor_id', 'project_id', 'agency_id', 'entity_id'):
            db[collection].create_index([('dataset_id', 1), (field, 1), ('recorded_at', 1), ('id', 1)])


def source_entity(db: Database[Any], dataset_id: str, kind: str, identity: str) -> dict[str, Any]:
    if kind == 'cases':
        return current(db, dataset_id, 'cases', identity)
    if kind not in ENTITY_COLLECTIONS:
        raise HTTPException(422, 'Unsupported document entity')
    row = db[f'ecosystem_{ENTITY_COLLECTIONS[kind]}'].find_one(
        {'dataset_id': dataset_id, 'id': identity}, {'_id': 0}
    )
    if not row:
        raise HTTPException(422, 'Referenced entity is unavailable in the selected dataset')
    return row


def current(
    db: Database[Any],
    dataset_id: str,
    kind: Literal['cases', 'documents'],
    identity: str,
    as_of: date | None = None,
    known_as_of: date | None = None,
) -> dict[str, Any]:
    collection = 'ecosystem_case_versions' if kind == 'cases' else 'ecosystem_document_versions'
    query = visible_scope(db, dataset_id) | {'id': identity}
    query.update(historical_scope(as_of, known_as_of))
    row = db[collection].find_one(query, {'_id': 0}, sort=[('revision', -1)])
    if not row:
        raise HTTPException(404, 'Record unavailable in this dataset and historical scope')
    return row


def ensure_access(actor: AuthUser, row: dict[str, Any]) -> None:
    if row.get('access_classification') in ('internal', 'restricted') and actor.role == Role.analyst:
        raise HTTPException(403, 'This document requires a reviewer or administrator')


def audit(db: Database[Any], actor: AuthUser, action: str, identity: str) -> None:
    from app.core.config import get_settings
    from app.repositories.audit import AuditRepository

    AuditRepository(db, get_settings()).write(actor.id, actor.email, action, 'governance', identity, {}, None)


def append(
    db: Database[Any], collection: str, row: dict[str, Any], actor: AuthUser, action: str
) -> dict[str, Any]:
    audit(db, actor, action + '.requested', row['id'])
    import json

    row['record_checksum'] = hashlib.sha256(
        json.dumps(
            {key: value for key, value in row.items() if key != 'record_checksum'},
            sort_keys=True,
            default=str,
        ).encode()
    ).hexdigest()
    try:
        db[collection].insert_one(dict(row))
    except DuplicateKeyError as error:
        raise HTTPException(409, 'The record changed. Refresh before retrying.') from error
    return row


def stamp(actor: AuthUser, effective: date | None, previous: dict[str, Any] | None = None) -> dict[str, Any]:
    day = effective or business_today()
    if day > business_today() or previous and day.isoformat() < previous['effective_from']:
        raise HTTPException(422, 'Effective date is outside the permitted history')
    return {
        'effective_from': day.isoformat(),
        'effective_to': None,
        'recorded_at': business_today().isoformat(),
        'recorded_timestamp': datetime.now(UTC).isoformat(),
        'changed_by': actor.id,
        'synthetic': True,
    }


def create_case(db: Database[Any], dataset_id: str, actor: AuthUser, body: CaseCreate) -> dict[str, Any]:
    require_writer(actor)
    source_entity(db, dataset_id, 'contractors', body.contractor_id)
    for kind, identity in [
        ('agencies', body.agency_id),
        ('projects', body.project_id),
        ('contracts', body.contract_id),
    ]:
        if identity:
            related = source_entity(db, dataset_id, kind, identity)
            if body.agency_id and related.get('agency_id') and related['agency_id'] != body.agency_id:
                raise HTTPException(422, 'Case references belong to different agencies')
            if related.get('contractor_id') and related['contractor_id'] != body.contractor_id:
                raise HTTPException(422, 'Case references belong to different contractors')
            if body.project_id and related.get('project_id') and related['project_id'] != body.project_id:
                raise HTTPException(422, 'Case references belong to different projects')
    for kind, identities in [('invoices', body.invoice_ids), ('transactions', body.transaction_ids)]:
        for identity in identities:
            related = source_entity(db, dataset_id, kind, identity)
            if related.get('contractor_id') != body.contractor_id:
                raise HTTPException(422, 'Financial evidence belongs to a different contractor')
    for identity in body.evidence_ids:
        evidence = current(db, dataset_id, 'documents', identity)
        ensure_access(actor, evidence)
        if evidence.get('contractor_id') and evidence['contractor_id'] != body.contractor_id:
            raise HTTPException(422, 'Document evidence belongs to a different contractor')
    initialize_workflows(db)
    row = body.model_dump(mode='json', exclude={'effective_date'}) | stamp(actor, body.effective_date)
    row.update(
        dataset_id=dataset_id,
        id='CASE-' + uuid.uuid4().hex,
        revision=1,
        status='open',
        previous_revision=None,
        assigned_to=actor.id,
        finding_type='observation',
        recovery_paise=0,
        initiating_authority=actor.id,
        access_classification='public',
        change_note='Case opened',
    )
    return append(db, 'ecosystem_case_versions', row, actor, 'case.create')


def transition_case(
    db: Database[Any], dataset_id: str, actor: AuthUser, identity: str, body: CaseTransition
) -> dict[str, Any]:
    require_writer(actor)
    row = current(db, dataset_id, 'cases', identity)
    if actor.role != Role.admin and row.get('assigned_to') not in (None, actor.id):
        raise HTTPException(403, 'Only the assigned reviewer or an administrator may change this case')
    if body.expected_revision != row['revision']:
        raise HTTPException(409, 'The case changed. Refresh before retrying.')
    if body.to_status not in CASE_TRANSITIONS.get(row['status'], set()):
        raise HTTPException(409, 'This case transition is not permitted')
    if row['category'] in ('suspension', 'debarment') and actor.role != Role.admin:
        raise HTTPException(403, 'Sanction decisions require an administrator')
    if body.to_status in ('reopened', 'appealed') and actor.role != Role.admin:
        raise HTTPException(403, 'Reopening and appeals require an administrator')
    if body.assigned_to:
        from bson import ObjectId

        if not ObjectId.is_valid(body.assigned_to) or not db.users.find_one(
            {'_id': ObjectId(body.assigned_to), 'is_active': True, 'role': {'$in': ['reviewer', 'admin']}}
        ):
            raise HTTPException(422, 'Assigned reviewer is unavailable')
        if actor.role != Role.admin and body.assigned_to != actor.id:
            raise HTTPException(403, 'Only administrators may reassign another reviewer')
    if body.to_status == 'response_received' and not body.response:
        raise HTTPException(422, 'Record the contractor response')
    if body.to_status == 'findings_recorded' and not body.finding_type:
        raise HTTPException(422, 'Choose the nature of the finding')
    if body.recovery_paise is not None and body.recovery_paise > row['exposure_paise']:
        raise HTTPException(422, 'Recorded recovery exceeds the stated exposure')
    updated = {key: value for key, value in row.items() if key not in ('enrichment_name', '_id')}
    updated.update(stamp(actor, body.effective_date, row))
    updated.update(
        status=body.to_status,
        revision=row['revision'] + 1,
        previous_revision=row['revision'],
        change_note=body.note,
        assigned_to=body.assigned_to or row.get('assigned_to') or actor.id,
    )
    for field in ('response', 'finding_type', 'recovery_paise'):
        value = getattr(body, field)
        if value is not None:
            updated[field] = value
    if body.to_status == 'closed':
        updated['closure_date'] = updated['effective_from']
    return append(db, 'ecosystem_case_versions', updated, actor, 'case.transition')


def document_content(body: str) -> str:
    return WATERMARK + '\n\n' + body


def create_document(
    db: Database[Any], dataset_id: str, actor: AuthUser, body: DocumentCreate
) -> dict[str, Any]:
    require_writer(actor)
    entity = source_entity(db, dataset_id, body.entity_type, body.entity_id)
    if body.issue_date > business_today() or body.expiration_date and body.expiration_date < body.issue_date:
        raise HTTPException(422, 'Document issue/expiration dates are inconsistent')
    ensure_access(actor, {'access_classification': body.access_classification})
    initialize_workflows(db)
    text = document_content(body.body)
    row = body.model_dump(mode='json') | stamp(actor, body.issue_date)
    row.update(
        dataset_id=dataset_id,
        id='DOC-' + uuid.uuid4().hex,
        revision=1,
        status='draft',
        previous_revision=None,
        body=text,
        content_checksum=hashlib.sha256(text.encode()).hexdigest(),
        storage_reference='generated-on-demand',
        issuing_authority=actor.id,
        verification_status='unverified_simulation',
        financial_year=f'{body.issue_date.year if body.issue_date.month >= 4 else body.issue_date.year - 1}',
        change_note='Synthetic document registered',
    )
    for field in (
        'contractor_id',
        'agency_id',
        'department_id',
        'project_id',
        'contract_id',
        'state_id',
        'district_id',
    ):
        if entity.get(field):
            row[field] = entity[field]
    entity_field = {
        'contractors': 'contractor_id',
        'agencies': 'agency_id',
        'departments': 'department_id',
        'projects': 'project_id',
        'contracts': 'contract_id',
    }.get(body.entity_type)
    if entity_field:
        row[entity_field] = body.entity_id
    return append(db, 'ecosystem_document_versions', row, actor, 'document.create')


def transition_document(
    db: Database[Any], dataset_id: str, actor: AuthUser, identity: str, body: DocumentTransition
) -> dict[str, Any]:
    require_writer(actor)
    row = current(db, dataset_id, 'documents', identity)
    ensure_access(actor, row)
    if body.expected_revision != row['revision']:
        raise HTTPException(409, 'The document changed. Refresh before retrying.')
    if body.to_status not in DOCUMENT_TRANSITIONS.get(row['status'], set()):
        raise HTTPException(409, 'This document transition is not permitted')
    if body.corrected_body is not None and body.to_status != 'draft':
        raise HTTPException(422, 'Corrections create a new draft revision')
    updated = {key: value for key, value in row.items() if key not in ('enrichment_name', '_id')}
    # Document corrections may be retrospective, but remain knowledge-dated at their actual recording date.
    updated.update(stamp(actor, body.effective_date))
    if updated['effective_from'] < row['issue_date']:
        raise HTTPException(422, 'A correction cannot precede document issuance')
    updated.update(
        status=body.to_status,
        revision=row['revision'] + 1,
        previous_revision=row['revision'],
        change_note=body.note,
    )
    if body.corrected_body is not None:
        updated['body'] = document_content(body.corrected_body)
    updated['content_checksum'] = hashlib.sha256(updated['body'].encode()).hexdigest()
    updated['verification_status'] = (
        'verified_within_simulation' if body.to_status == 'verified' else 'unverified_simulation'
    )
    return append(db, 'ecosystem_document_versions', updated, actor, 'document.transition')


def checked_content(row: dict[str, Any]) -> str:
    text = str(row['body'])
    if not text.startswith(WATERMARK) or hashlib.sha256(text.encode()).hexdigest() != row['content_checksum']:
        raise HTTPException(409, 'Document checksum verification failed')
    return text
