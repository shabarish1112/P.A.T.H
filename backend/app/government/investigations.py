"""Append-only investigation aggregates. Each command commits one atomic case revision."""

import copy
import hashlib
import json
import uuid
from collections import Counter
from datetime import UTC, date, datetime
from typing import Any

from bson import BSON, ObjectId
from fastapi import HTTPException
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.government.workflows import ENTITY_COLLECTIONS, audit, business_today, source_entity, visible_scope
from app.repositories.leases import LeaseRepository
from app.schemas.auth import AuthUser
from app.schemas.investigations import CaseCommand, Grant, InvestigationCreate, LifecyclePolicy, Source

WATERMARK = 'SYNTHETIC DEMONSTRATION — NOT AN OFFICIAL GOVERNMENT INVESTIGATION.'
TRANSITIONS = {
    'observation_received': {'preliminary_review'},
    'preliminary_review': {
        'case_opened',
        'insufficient_evidence',
        'legitimate_unusual',
        'data_quality',
        'referred',
    },
    'case_opened': {'investigator_assigned'},
    'investigator_assigned': {'evidence_collection'},
    'evidence_collection': {'financial_analysis'},
    'financial_analysis': {'response_requested', 'findings_drafted'},
    'response_requested': {'response_received'},
    'response_received': {'financial_analysis', 'findings_drafted'},
    'findings_drafted': {'supervisory_review'},
    'supervisory_review': {'decision_recorded', 'returned'},
    'returned': {'evidence_collection'},
    'decision_recorded': {'corrective_action', 'closed', 'closed_no_adverse'},
    'corrective_action': {'closed'},
    'insufficient_evidence': {'closed_no_adverse'},
    'legitimate_unusual': {'closed_no_adverse'},
    'data_quality': {'closed_no_adverse', 'evidence_collection'},
    'referred': {'closed_no_adverse'},
    'closed': {'reopened', 'appealed'},
    'closed_no_adverse': {'reopened', 'appealed'},
    'reopened': {'case_opened'},
    'appealed': {'supervisory_review'},
}
CLOSED = {'closed', 'closed_no_adverse'}
CAPABILITIES = {
    'director': {
        'create',
        'assign',
        'work',
        'evidence',
        'response',
        'review',
        'recovery',
        'research',
        'financial',
    },
    'senior_investigator': {'create', 'work', 'evidence', 'response', 'financial'},
    'financial_analyst': {'create', 'evidence', 'financial'},
    'government_auditor': {'create', 'evidence'},
    'evidence_officer': {'evidence'},
    'department_reviewer': {'response'},
    'research_analyst': {'research'},
    'read_only': set(),
}
PARTS = (
    'entities',
    'evidence',
    'tasks',
    'notes',
    'responses',
    'findings',
    'exposures',
    'recoveries',
    'links',
    'graph_views',
)
SOURCES = ENTITY_COLLECTIONS | {
    'persons': 'persons',
    'ownership': 'ownership_relationships',
    'allocations': 'payment_allocations',
    'budgets': 'budget_allocations',
    'releases': 'fund_releases',
}


def checksum(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str, ensure_ascii=True).encode()
    ).hexdigest()


def now() -> str:
    return datetime.now(UTC).isoformat()


def initialize(db: Database[Any]) -> None:
    for collection in ('investigation_versions', 'investigation_grants', 'investigation_policies'):
        db[collection].create_index([('dataset_id', 1), ('id', 1), ('revision', 1)], unique=True)
    db.investigation_versions.create_index([('dataset_id', 1), ('department_id', 1), ('recorded_at', 1)])
    # A source-anchored initial referral is claimed once, including simultaneous requests.
    db.investigation_versions.create_index('initial_correlation', unique=True, sparse=True)
    db.investigation_custody.create_index(
        [('dataset_id', 1), ('case_id', 1), ('evidence_id', 1), ('sequence', 1)], unique=True
    )
    if get_settings().investigation_storage_mode == 'blocks':
        db.investigation_parts.create_index(
            [('dataset_id', 1), ('case_id', 1), ('part', 1), ('digest', 1)], unique=True
        )


def record_custody(db: Database[Any], row: dict[str, Any], actor: AuthUser, action: str) -> None:
    initialize(db)
    for evidence in row['evidence']:
        if checksum(evidence['snapshot']) != evidence['content_checksum']:
            raise HTTPException(409, 'Evidence checksum mismatch')
        scope = {'dataset_id': row['dataset_id'], 'case_id': row['id'], 'evidence_id': evidence['id']}
        for _ in range(3):
            previous = db.investigation_custody.find_one(scope, {'_id': 0}, sort=[('sequence', -1)])
            event = scope | {
                'id': uuid.uuid4().hex,
                'sequence': previous['sequence'] + 1 if previous else 1,
                'previous_checksum': previous['checksum'] if previous else None,
                'actor_id': actor.id,
                'at': now(),
                'action': action,
                'content_checksum': evidence['content_checksum'],
                'case_revision': row['revision'],
            }
            event['checksum'] = checksum(event)
            try:
                db.investigation_custody.insert_one(dict(event))
                break
            except DuplicateKeyError:
                continue
        else:
            raise HTTPException(409, 'Concurrent custody recording; retry retrieval/export')


def grant(db: Database[Any], dataset: str, user: str) -> dict[str, Any]:
    return db.investigation_grants.find_one(
        {'dataset_id': dataset, 'id': user}, {'_id': 0}, sort=[('revision', -1)]
    ) or {'roles': [], 'departments': [], 'revision': 0}


def capabilities(access: dict[str, Any]) -> set[str]:
    return set().union(*(CAPABILITIES[role] for role in access['roles'])) if access['roles'] else set()


def lifecycle_policy(db: Database[Any], dataset: str) -> dict[str, Any]:
    return db.investigation_policies.find_one(
        {'dataset_id': dataset, 'id': 'case-lifecycle'}, {'_id': 0}, sort=[('revision', -1)]
    ) or {'revision': 0, 'transitions': {key: sorted(value) for key, value in TRANSITIONS.items()}}


def set_policy(db: Database[Any], dataset: str, actor: AuthUser, body: LifecyclePolicy) -> dict[str, Any]:
    if actor.role.value != 'admin':
        raise HTTPException(403, 'Only administrators configure lifecycle policy')
    if set(body.transitions) != set(TRANSITIONS) or any(
        set(targets) - TRANSITIONS[state] for state, targets in body.transitions.items()
    ):
        raise HTTPException(
            422, 'Policies may enable/disable supported edges, never bypass mandatory review states'
        )
    previous = lifecycle_policy(db, dataset)
    if previous['revision'] != body.expected_revision:
        raise HTTPException(409, 'Lifecycle policy changed; refresh')
    initialize(db)
    return insert(
        db,
        'investigation_policies',
        {
            'id': 'case-lifecycle',
            'dataset_id': dataset,
            'revision': previous['revision'] + 1,
            'transitions': body.transitions,
            'reason': body.reason,
            'actor_id': actor.id,
            'recorded_at': now(),
        },
        actor,
        'investigation.policy',
    )


def user(db: Database[Any], identity: str) -> dict[str, Any]:
    row = db.users.find_one({'_id': ObjectId(identity)}) if ObjectId.is_valid(identity) else None
    if not row or not row.get('is_active', True):
        raise HTTPException(422, 'Select an active application user')
    return row


def department_scope(access: dict[str, Any], department: str) -> bool:
    return bool(access['roles']) and (not access['departments'] or department in access['departments'])


def permit(
    db: Database[Any], dataset: str, actor: AuthUser, row: dict[str, Any], ability: str = ''
) -> dict[str, Any]:
    access = grant(db, dataset, actor.id)
    if actor.role.value == 'admin' and not ability:
        return access
    if not department_scope(access, row['department_id']) or (
        access['departments']
        and not set(row.get('department_ids', [row['department_id']])) <= set(access['departments'])
    ):
        raise HTTPException(403, 'Investigation is outside your authorized department scope')
    roles = set(access['roles'])
    if (
        'senior_investigator' in roles
        and not roles - {'senior_investigator', 'read_only'}
        and actor.id not in {row.get('investigator_id'), row.get('supervisor_id'), row.get('created_by')}
    ):
        raise HTTPException(403, 'This case is not assigned to you')
    if row.get('research_restricted') and 'research' not in capabilities(access):
        raise HTTPException(403, 'Restricted experimental observation')
    if ability and ability not in capabilities(access):
        raise HTTPException(403, 'Your investigation specialty cannot perform this action')
    return access


def set_grant(db: Database[Any], dataset: str, actor: AuthUser, body: Grant) -> dict[str, Any]:
    if actor.role.value != 'admin':
        raise HTTPException(403, 'Only system administrators manage investigation grants')
    initialize(db)
    user(db, body.user_id)
    for identity in body.departments:
        source_entity(db, dataset, 'departments', identity)
    previous = grant(db, dataset, body.user_id)
    if previous['revision'] != body.expected_revision:
        raise HTTPException(409, 'Grant changed; refresh first')
    row = body.model_dump() | {
        'id': body.user_id,
        'dataset_id': dataset,
        'revision': previous['revision'] + 1,
        'changed_by': actor.id,
        'recorded_at': now(),
    }
    row.pop('expected_revision')
    return insert(db, 'investigation_grants', row, actor, 'investigation.grant')


def insert(
    db: Database[Any], collection: str, row: dict[str, Any], actor: AuthUser, action: str
) -> dict[str, Any]:
    audit(db, actor, action + '.requested', row['id'])
    stored = copy.deepcopy(row)
    stored.pop('_parts', None)
    if collection == 'investigation_versions' and get_settings().investigation_storage_mode == 'blocks':
        stored['_parts'] = {}
        for part in PARTS:
            blocks = []
            for offset in range(0, len(row[part]), 25):
                items = row[part][offset : offset + 25]
                if len(BSON.encode({'items': items})) > 8 * 1024 * 1024:
                    raise HTTPException(413, 'Evidence section is too large; attach smaller source records')
                digest = checksum(items)
                block = {
                    'dataset_id': row['dataset_id'],
                    'case_id': row['id'],
                    'part': part,
                    'digest': digest,
                }
                try:
                    db.investigation_parts.insert_one(block | {'items': items})
                except DuplicateKeyError:
                    saved = db.investigation_parts.find_one(block)
                    if not saved or checksum(saved['items']) != digest:
                        raise HTTPException(
                            409, 'Investigation section integrity verification failed'
                        ) from None
                blocks.append(digest)
            stored['_parts'][part] = blocks
            stored[part] = []
    stored['record_checksum'] = checksum({k: v for k, v in stored.items() if k != 'record_checksum'})
    if len(BSON.encode(stored)) > 8 * 1024 * 1024:
        raise HTTPException(413, 'Case manifest exceeds the safe storage limit')
    row['record_checksum'] = stored['record_checksum']
    try:
        db[collection].insert_one(stored)
    except DuplicateKeyError as error:
        raise HTTPException(
            409, 'Concurrent revision or duplicate source referral; refresh and inspect related cases'
        ) from error
    return row


def hydrate(db: Database[Any], row: dict[str, Any]) -> dict[str, Any]:
    for part in row.get('_parts', {}):
        row[part] = read_part(db, row, part)
    return row


def part_page(
    db: Database[Any], row: dict[str, Any], part: str, access: dict[str, Any], offset: int, limit: int
) -> dict[str, Any]:
    privileged = bool(set(access['roles']) & {'director', 'senior_investigator', 'evidence_officer'})
    selected = []
    skipped = 0
    blocks = row.get('_parts', {}).get(part)
    for digest in blocks if blocks is not None else [None]:
        if digest is None:
            items = row[part]
        else:
            block = db.investigation_parts.find_one(
                {
                    'dataset_id': row['dataset_id'],
                    'case_id': row['id'],
                    'part': part,
                    'digest': digest,
                },
                {'_id': 0, 'items': 1},
            )
            if not block or checksum(block['items']) != digest:
                raise HTTPException(409, 'Investigation section integrity verification failed')
            items = block['items']
        for item in items:
            if (
                part in {'notes', 'evidence'}
                and not privileged
                and item.get('classification') == 'restricted'
            ):
                continue
            if skipped < offset:
                skipped += 1
                continue
            selected.append(item)
            if len(selected) > limit:
                return {'items': selected[:limit], 'next_offset': offset + limit}
    return {'items': selected, 'next_offset': None}


def read_part(db: Database[Any], row: dict[str, Any], part: str) -> list[dict[str, Any]]:
    if '_parts' not in row:
        return row[part]
    items = []
    for digest in row['_parts'][part]:
        block = db.investigation_parts.find_one(
            {
                'dataset_id': row['dataset_id'],
                'case_id': row['id'],
                'part': part,
                'digest': digest,
            },
            {'_id': 0, 'items': 1},
        )
        if not block or checksum(block['items']) != digest:
            raise HTTPException(409, 'Investigation section integrity verification failed')
        items.extend(block['items'])
    return items


def current(
    db: Database[Any], dataset: str, identity: str, as_of: str = '', *, load_parts: bool = True
) -> dict[str, Any]:
    query: dict[str, Any] = {'dataset_id': dataset, 'id': identity}
    if as_of:
        query['recorded_at'] = {'$lte': as_of + 'T23:59:59.999999+00:00'}
    row = db.investigation_versions.find_one(query, {'_id': 0}, sort=[('revision', -1)])
    if not row:
        raise HTTPException(404, 'Investigation unavailable in the selected dataset/date')
    if checksum({k: v for k, v in row.items() if k != 'record_checksum'}) != row['record_checksum']:
        raise HTTPException(409, 'Case integrity verification failed')
    return hydrate(db, row) if load_parts else row


def source(db: Database[Any], dataset: str, ref: Source) -> dict[str, Any]:
    query: dict[str, Any] = {'dataset_id': dataset, 'id': ref.id}
    if ref.kind == 'documents':
        collection = 'ecosystem_document_versions'
        query.update(visible_scope(db, dataset))
        if ref.revision:
            query['revision'] = ref.revision
    elif ref.kind in SOURCES:
        collection = 'ecosystem_' + SOURCES[ref.kind]
    elif ref.kind in {'rule_observations', 'exceptions', 'alerts', 'features'}:
        collection = {
            'rule_observations': 'financial_observations',
            'exceptions': 'intelligence_exceptions',
            'alerts': 'forensic_alerts',
            'features': 'forensic_features',
        }[ref.kind]
    else:
        raise HTTPException(422, 'Unsupported evidence source type')
    row = db[collection].find_one(query, {'_id': 0}, sort=[('revision', -1)])
    if not row:
        raise HTTPException(422, 'Evidence source unavailable in this dataset')
    return row


def latest(db: Database[Any], dataset: str) -> list[dict[str, Any]]:
    return [
        hydrate(db, row)
        for row in db.investigation_versions.aggregate(
            [
                {'$match': {'dataset_id': dataset}},
                {'$sort': {'id': 1, 'revision': -1}},
                {'$group': {'_id': '$id', 'row': {'$first': '$$ROOT'}}},
                {'$replaceRoot': {'newRoot': '$row'}},
                {'$project': {'_id': 0}},
            ]
        )
    ]


def visible(db: Database[Any], dataset: str, actor: AuthUser) -> list[dict[str, Any]]:
    rows = []
    for row in latest(db, dataset):
        try:
            permit(db, dataset, actor, row)
            rows.append(row)
        except HTTPException as error:
            if error.status_code != 403:
                raise
    return rows


def evidence_item(ref: Source, snapshot: dict[str, Any], actor: AuthUser, reason: str) -> dict[str, Any]:
    return {
        'id': 'EV-' + uuid.uuid4().hex,
        'source': ref.model_dump(),
        'source_version': snapshot.get('revision') or snapshot.get('source_version_id'),
        'category': ref.kind,
        'description': reason,
        'collected_by': actor.id,
        'collected_at': now(),
        'source_date': snapshot.get('effective_from'),
        'classification': 'internal',
        'snapshot': snapshot,
        'content_checksum': checksum(snapshot),
        'verification': 'registered',
        'events': [{'action': 'registered', 'actor_id': actor.id, 'at': now(), 'reason': reason}],
    }


def create(db: Database[Any], dataset: str, actor: AuthUser, body: InvestigationCreate) -> dict[str, Any]:
    leases = LeaseRepository(db)
    owner = uuid.uuid4().hex
    if not leases.acquire('investigation-financial:' + dataset, owner, 60):
        raise HTTPException(409, 'Another investigation command is committing; retry')
    try:
        return create_case(db, dataset, actor, body, owner)
    finally:
        leases.release('investigation-financial:' + dataset, owner)


def create_case(
    db: Database[Any], dataset: str, actor: AuthUser, body: InvestigationCreate, owner: str
) -> dict[str, Any]:
    initialize(db)
    source_entity(db, dataset, 'departments', body.department_id)
    row: dict[str, Any] = body.model_dump(mode='json', exclude={'sources'}) | {
        'id': 'INV-' + uuid.uuid4().hex,
        'dataset_id': dataset,
        'revision': 1,
        'created_by': actor.id,
        'created_at': now(),
        'recorded_at': now(),
        'status': 'observation_received',
        'review_status': 'not_submitted',
        'investigator_id': None,
        'supervisor_id': None,
        'closure_date': None,
        'research_restricted': body.initiation_source == 'experimental_research',
        'department_ids': [body.department_id],
        **{key: [] for key in PARTS},
    }
    permit(db, dataset, actor, row, 'create')
    refs = sorted(body.sources, key=lambda ref: (ref.kind, ref.id))
    for referral in list(refs):
        anchor = source(db, dataset, referral)
        if referral.kind == 'exceptions' and anchor.get('source_kind') in SOURCES:
            refs.append(Source(kind=anchor['source_kind'], id=anchor['source_id']))
        elif referral.kind == 'rule_observations' and anchor.get('entity_id'):
            refs.append(Source(kind='transactions', id=anchor['entity_id']))
    refs = list({(ref.kind, ref.id): ref for ref in refs}.values())
    for ref in refs:
        snapshot = source(db, dataset, ref)
        if (
            ref.kind == 'rule_observations'
            and snapshot.get('channel') != 'financial_rule'
            and not row['research_restricted']
        ):
            raise HTTPException(422, 'Statistical observations require a restricted experimental referral')
        if (
            ref.kind in {'alerts', 'features'}
            and body.initiation_source != 'experimental_research'
            and (
                ref.kind != 'alerts'
                or not db.forensic_reviews.find_one({'dataset_id': dataset, 'alert_id': ref.id})
            )
        ):
            raise HTTPException(
                422, 'Experimental evidence requires restricted research or a stored human review'
            )
        access = grant(db, dataset, actor.id)
        include_source_scope(row, snapshot, ref.kind, ref.id, access)
        if snapshot.get('access_classification') == 'restricted' and not set(access['roles']) & {
            'director',
            'evidence_officer',
        }:
            raise HTTPException(403, 'Restricted source requires evidence authority')
        ev = evidence_item(ref, snapshot, actor, body.description)
        if snapshot.get('access_classification') == 'restricted':
            ev['classification'] = 'restricted'
        row['evidence'].append(ev)
        for kind, key in [
            ('contractors', 'contractor_id'),
            ('agencies', 'agency_id'),
            ('projects', 'project_id'),
            ('contracts', 'contract_id'),
        ]:
            if snapshot.get(key):
                item = {
                    'kind': kind,
                    'id': snapshot[key],
                    'relation': 'context',
                    'support': ref.model_dump(),
                    'date': snapshot.get('effective_from'),
                }
                if item not in row['entities']:
                    row['entities'].append(item)
    correlations = related(db, dataset, actor, refs)
    if correlations and not body.related_case_id:
        raise HTTPException(
            409,
            {
                'message': 'Related financial source already has a case; link it explicitly',
                'case_ids': correlations,
            },
        )
    if body.related_case_id:
        target = current(db, dataset, body.related_case_id)
        permit(db, dataset, actor, target)
        if len(body.correlation_reason) < 10:
            raise HTTPException(422, 'Explain why a separate related case is required')
        row['links'].append({'case_id': target['id'], 'reason': body.correlation_reason, 'kind': 'related'})
    elif refs:
        row['initial_correlation'] = checksum([dataset, [(ref.kind, ref.id) for ref in refs]])
    row['event'] = {'action': 'created', 'actor_id': actor.id, 'at': now(), 'reason': body.description}
    if not LeaseRepository(db).renew('investigation-financial:' + dataset, owner, 60):
        raise HTTPException(409, 'Investigation lease expired; no revision committed')
    return insert(db, 'investigation_versions', row, actor, 'investigation.created')


def related(db: Database[Any], dataset: str, actor: AuthUser, refs: list[Source]) -> list[str]:
    keys = (
        set().union(*(financial_source_keys(ref.model_dump(), source(db, dataset, ref)) for ref in refs))
        if refs
        else set()
    )
    matches = []
    for row in latest(db, dataset):
        if not any(keys & financial_source_keys(ev['source'], ev['snapshot']) for ev in row['evidence']):
            continue
        try:
            permit(db, dataset, actor, row)
            matches.append(row['id'])
        except HTTPException:
            matches.append('restricted-related-case')
    return matches


def financial_source_keys(ref: dict[str, Any], snapshot: dict[str, Any]) -> set[tuple[str, str]]:
    keys = {(ref['kind'], ref['id'])}
    for kind, field in [
        ('invoices', 'invoice_id'),
        ('contracts', 'contract_id'),
        ('transactions', 'transaction_id'),
        ('payments', 'payment_id'),
    ]:
        if snapshot.get(field):
            keys.add((kind, snapshot[field]))
    return keys


def find_item(row: dict[str, Any], part: str, identity: str | None) -> dict[str, Any]:
    item = next((item for item in row[part] if item['id'] == identity), None)
    if not item:
        raise HTTPException(422, f'Select an existing {part} record')
    return item


def command(
    db: Database[Any], dataset: str, actor: AuthUser, identity: str, body: CaseCommand
) -> dict[str, Any]:
    owner = uuid.uuid4().hex
    leases = LeaseRepository(db)
    if not leases.acquire('investigation-financial:' + dataset, owner, 60):
        raise HTTPException(409, 'Another investigation command is committing; retry')
    try:
        return apply_command(db, dataset, actor, identity, body, owner)
    finally:
        leases.release('investigation-financial:' + dataset, owner)


def apply_command(
    db: Database[Any], dataset: str, actor: AuthUser, identity: str, body: CaseCommand, owner: str
) -> dict[str, Any]:
    previous = current(db, dataset, identity)
    ability = {
        'assign': 'assign',
        'task_status': '',
        'evidence': 'evidence',
        'evidence_event': 'evidence',
        'entity': 'evidence',
        'response': 'response',
        'response_request': 'work',
        'response_review': 'work',
        'finding_review': 'review',
        'recovery': 'recovery',
        'recovery_adjustment': 'recovery',
        'settlement': 'recovery',
        'exposure': 'financial',
    }.get(body.action, 'work')
    if body.action == 'transition' and body.status in {
        'decision_recorded',
        'returned',
        'closed',
        'closed_no_adverse',
    }:
        ability = 'review'
    # Directors/senior investigators can also prepare financial analysis.
    access = permit(db, dataset, actor, previous)
    if ability == 'financial' and capabilities(access) & {'work', 'review'}:
        ability = 'work'
    permit(db, dataset, actor, previous, ability)
    if previous['revision'] != body.expected_revision:
        raise HTTPException(409, 'Case changed; refresh before submitting')
    if previous['status'] in CLOSED and body.action != 'transition':
        raise HTTPException(409, 'Reopen the case before modifying it')
    row = copy.deepcopy(previous)
    row.pop('initial_correlation', None)
    for evidence_id in body.evidence_ids + body.contradictory_evidence:
        ev = find_item(row, 'evidence', evidence_id)
        if checksum(ev['snapshot']) != ev['content_checksum']:
            raise HTTPException(409, 'Evidence integrity verification failed')
    base = {'id': uuid.uuid4().hex, 'actor_id': actor.id, 'at': now(), 'reason': body.reason}
    if body.action == 'assign':
        if not body.user_id or not body.supervisor_id:
            raise HTTPException(422, 'Select investigator and supervising officer')
        for who, role in [(body.user_id, 'senior_investigator'), (body.supervisor_id, 'director')]:
            user(db, who)
            target_access = grant(db, dataset, who)
            if role not in target_access['roles'] or not department_scope(
                target_access, row['department_id']
            ):
                raise HTTPException(422, 'Assigned user lacks the required specialty or department scope')
        row.update(investigator_id=body.user_id, supervisor_id=body.supervisor_id, assigned_at=now())
    elif body.action == 'transition':
        policy = lifecycle_policy(db, dataset)
        if body.status not in policy['transitions'][row['status']]:
            raise HTTPException(409, 'Transition disabled by current dataset lifecycle policy')
        row['lifecycle_policy_revision'] = policy['revision']
        transition(row, actor, body)
    elif body.action in {'entity', 'evidence'}:
        if not body.source:
            raise HTTPException(422, 'A typed source reference is required')
        snapshot = source(db, dataset, body.source)
        include_source_scope(row, snapshot, body.source.kind, body.source.id, access)
        if body.source.kind in {'features', 'alerts'} and 'research' not in capabilities(access):
            raise HTTPException(403, 'Experimental evidence requires a research grant')
        if snapshot.get('access_classification') == 'restricted' and not set(access['roles']) & {
            'director',
            'evidence_officer',
        }:
            raise HTTPException(403, 'Restricted document requires director or evidence officer')
        if body.action == 'entity':
            if not body.evidence_ids:
                raise HTTPException(422, 'Typed relationships require supporting case evidence')
            row['entities'].append(
                body.source.model_dump()
                | {
                    'relation': body.relation,
                    'support': body.evidence_ids,
                    'date': snapshot.get('effective_from'),
                }
            )
        else:
            if any(ev['source'] == body.source.model_dump() for ev in row['evidence']):
                raise HTTPException(409, 'This source version is already attached')
            ev = evidence_item(body.source, snapshot, actor, body.reason)
            ev['classification'] = (
                'restricted' if snapshot.get('access_classification') == 'restricted' else body.classification
            )
            row['evidence'].append(ev)
    elif body.action == 'evidence_event':
        ev = find_item(row, 'evidence', body.item_id)
        if checksum(ev['snapshot']) != ev['content_checksum']:
            raise HTTPException(409, 'Evidence checksum mismatch')
        if body.status not in {'accessed', 'verified', 'transferred', 'exported', 'archived'}:
            raise HTTPException(422, 'Unsupported custody event')
        ev['events'].append(base | {'action': body.status, 'previous_checksum': checksum(ev['events'])})
        ev['verification'] = body.status if body.status in {'verified', 'archived'} else ev['verification']
    elif body.action == 'task':
        if not body.title or not body.user_id or not body.due_date:
            raise HTTPException(422, 'Task title, assignee and due date are required')
        target = grant(db, dataset, body.user_id)
        if not department_scope(target, row['department_id']):
            raise HTTPException(422, 'Task assignee is outside the case scope')
        if not capabilities(target):
            raise HTTPException(422, 'Task assignee must have a working investigation specialty')
        user(db, body.user_id)
        row['tasks'].append(
            base
            | {
                'title': body.title,
                'priority': body.priority,
                'assigned_user': body.user_id,
                'due_date': body.due_date.isoformat(),
                'status': 'pending',
                'evidence_ids': body.evidence_ids,
                'history': [],
            }
        )
    elif body.action == 'task_status':
        if not capabilities(access):
            raise HTTPException(403, 'A working investigation grant is required')
        task = find_item(row, 'tasks', body.item_id)
        if actor.id != task['assigned_user'] and 'director' not in access['roles']:
            raise HTTPException(403, 'Only the assignee or director may update this task')
        if body.status not in {
            'pending',
            'in_progress',
            'blocked',
            'awaiting_response',
            'completed',
            'cancelled',
        }:
            raise HTTPException(422, 'Invalid task status')
        task['history'].append(base | {'previous': task['status'], 'status': body.status})
        task.update(status=body.status, completion_date=now() if body.status == 'completed' else None)
    elif body.action == 'note':
        row['notes'].append(base | {'classification': body.classification, 'evidence_ids': body.evidence_ids})
    elif body.action == 'response_request':
        if not body.due_date:
            raise HTTPException(422, 'Response deadline is required')
        row['responses'].append(
            base
            | {
                'due_date': body.due_date.isoformat(),
                'status': 'requested',
                'response': None,
                'assessment': None,
                'evidence_ids': body.evidence_ids,
            }
        )
    elif body.action == 'response':
        item = find_item(row, 'responses', body.item_id)
        if item['status'] not in {'requested', 'clarification_requested'}:
            raise HTTPException(409, 'Response is not awaiting a reply')
        item.update(response=base | {'evidence_ids': body.evidence_ids}, status='received')
    elif body.action == 'response_review':
        item = find_item(row, 'responses', body.item_id)
        if not item['response'] or body.status not in {
            'sufficient',
            'insufficient',
            'clarification_requested',
        }:
            raise HTTPException(422, 'Review a received response with a valid assessment')
        item.update(assessment=base, status=body.status)
    elif body.action == 'finding':
        if body.status not in {
            'accounting_inconsistency',
            'compliance_issue',
            'legitimate_activity',
            'insufficient_evidence',
            'data_quality',
            'further_review',
            'no_adverse',
        }:
            raise HTTPException(422, 'Select a supported evidence-based finding outcome')
        if not body.policy or not body.limitations or not body.evidence_ids:
            raise HTTPException(422, 'Findings require policy, supporting evidence and limitations')
        if body.amount_paise is not None:
            keys = {
                ev['source']['kind'] + ':' + ev['source']['id']
                for ev in row['evidence']
                if ev['id'] in body.evidence_ids
            }
            if body.financial_key not in keys:
                raise HTTPException(422, 'Financial findings require a canonical supporting source key')
        if body.item_id:
            find_item(row, 'findings', body.item_id)
        row['findings'].append(
            base
            | {
                'previous_version': body.item_id,
                'outcome': body.status or 'further_review',
                'policy': body.policy,
                'supporting_evidence': body.evidence_ids,
                'contradictory_evidence': body.contradictory_evidence,
                'explanation': body.explanation,
                'limitations': body.limitations,
                'recommendation': body.recommendation,
                'financial_impact_paise': body.amount_paise,
                'financial_key': body.financial_key,
                'review': None,
            }
        )
        row['review_status'] = 'draft'
    elif body.action == 'finding_review':
        item = find_item(row, 'findings', body.item_id)
        if item['actor_id'] == actor.id:
            raise HTTPException(403, 'An independent supervising officer must review the finding')
        if actor.id != row['supervisor_id']:
            raise HTTPException(403, 'Only the assigned supervisor may approve this finding')
        if body.status not in {'approved', 'returned', 'rejected'}:
            raise HTTPException(422, 'Invalid supervisory assessment')
        if item['review']:
            raise HTTPException(409, 'Record a finding revision before another assessment')
        item['review'] = base | {'status': body.status}
        row['review_status'] = body.status
    elif body.action == 'exposure':
        if (
            body.amount_paise is None
            or not body.exposure_kind
            or not body.financial_key
            or not body.evidence_ids
        ):
            raise HTTPException(422, 'Amount, financial key, measure and evidence are required')
        source_keys = {
            ev['source']['kind'] + ':' + ev['source']['id']
            for ev in row['evidence']
            if ev['id'] in body.evidence_ids
        }
        if body.financial_key not in source_keys:
            raise HTTPException(422, 'Use the canonical kind:ID of supporting evidence as the shared key')
        if body.exposure_kind in {'verified_discrepancy', 'established_loss'}:
            raise HTTPException(422, 'Established amounts must come from independently approved findings')
        row['exposures'].append(
            base
            | {
                'amount_paise': body.amount_paise,
                'kind': body.exposure_kind,
                'financial_key': body.financial_key,
                'evidence_ids': body.evidence_ids,
            }
        )
    elif body.action == 'recovery':
        finding = find_item(row, 'findings', body.item_id)
        if (
            row['status'] not in {'decision_recorded', 'corrective_action'}
            or not finding['review']
            or finding['review']['status'] != 'approved'
        ):
            raise HTTPException(409, 'Recovery requires an approved finding and formal case decision')
        if (
            finding['outcome'] != 'accounting_inconsistency'
            or body.amount_paise is None
            or body.amount_paise > (finding['financial_impact_paise'] or 0)
        ):
            raise HTTPException(422, 'Recovery cannot exceed the established accounting discrepancy')
        claim = {
            (ev['source']['kind'], ev['source']['id'])
            for ev in row['evidence']
            if ev['id'] in finding['supporting_evidence']
        }
        for other in latest(db, dataset):
            if other['id'] == identity:
                continue
            for obligation in other['recoveries']:
                other_finding = find_item(other, 'findings', obligation['finding_id'])
                other_refs = {
                    (ev['source']['kind'], ev['source']['id'])
                    for ev in other['evidence']
                    if ev['id'] in other_finding['supporting_evidence']
                }
                if claim & other_refs:
                    raise HTTPException(
                        409, 'An overlapping financial source already has a recovery obligation'
                    )
        if any(item['finding_id'] == finding['id'] for item in row['recoveries']):
            raise HTTPException(409, 'A recovery obligation already exists for this finding')
        row['recoveries'].append(
            base
            | {
                'finding_id': finding['id'],
                'approved_paise': body.amount_paise,
                'schedule': body.due_date.isoformat() if body.due_date else None,
                'settlements': [],
                'contractor_id': finding_subject(row, finding).get('contractor_id'),
                'agency_id': finding_subject(row, finding).get('agency_id'),
                'adjustments': [],
            }
        )
    elif body.action == 'recovery_adjustment':
        recovery = find_item(row, 'recoveries', body.item_id)
        finding = find_item(row, 'findings', body.finding_id)
        if (
            row['status'] not in {'decision_recorded', 'corrective_action'}
            or not finding['review']
            or finding['review']['status'] != 'approved'
            or finding['outcome'] != 'accounting_inconsistency'
        ):
            raise HTTPException(
                409, 'Adjustment requires a current approved financial finding and formal decision'
            )
        if body.amount_paise is None or not sum(
            entry['amount_paise'] for entry in recovery['settlements']
        ) <= body.amount_paise <= (finding['financial_impact_paise'] or 0):
            raise HTTPException(
                422, 'Adjusted obligation must cover settled cash and not exceed the approved finding'
            )
        previous_finding = find_item(row, 'findings', recovery['finding_id'])
        if previous_finding['financial_key'] != finding['financial_key']:
            raise HTTPException(422, 'An adjustment must concern the same canonical financial discrepancy')
        recovery.setdefault('adjustments', []).append(
            base
            | {
                'previous_approved_paise': recovery['approved_paise'],
                'approved_paise': body.amount_paise,
                'finding_id': finding['id'],
            }
        )
        recovery.update(approved_paise=body.amount_paise, finding_id=finding['id'])
    elif body.action == 'settlement':
        recovery = find_item(row, 'recoveries', body.item_id)
        if not body.source or body.source.kind != 'transactions':
            raise HTTPException(422, 'Select an actual recovery ledger transaction')
        tx = source(db, dataset, body.source)
        payment = source(db, dataset, Source(kind='payments', id=tx['payment_id']))
        if tx.get('transaction_type') not in {'recovery', 'refund'} or payment.get('status') != 'settled':
            raise HTTPException(422, 'Only a settled recovery/refund can satisfy the obligation')
        responsible = finding_subject(row, find_item(row, 'findings', recovery['finding_id']))
        if tx.get('contractor_id') != responsible['contractor_id'] or (
            responsible.get('agency_id') and tx.get('agency_id') != responsible['agency_id']
        ):
            raise HTTPException(422, 'Ledger recovery does not match the obligation contractor and agency')
        if payment.get('amount_paise') != abs(tx['amount_paise']):
            raise HTTPException(422, 'Recovery payment and ledger amounts must reconcile exactly')
        subjects = {entity['id'] for entity in row['entities'] if entity['kind'] == 'contractors'}
        if tx.get('contractor_id') not in subjects:
            raise HTTPException(422, 'Recovery transaction belongs to a different contractor')
        used = {
            entry['transaction_id']
            for case in latest(db, dataset)
            for obligation in case['recoveries']
            for entry in obligation['settlements']
        }
        if tx['id'] in used:
            raise HTTPException(409, 'This recovery transaction is already allocated')
        amount = abs(tx['amount_paise'])
        if (
            amount + sum(entry['amount_paise'] for entry in recovery['settlements'])
            > recovery['approved_paise']
        ):
            raise HTTPException(422, 'Settlement exceeds the outstanding obligation')
        recovery['settlements'].append(
            base | {'transaction_id': tx['id'], 'amount_paise': amount, 'source_checksum': checksum(tx)}
        )
    elif body.action == 'link_case':
        other = current(db, dataset, body.item_id or '')
        permit(db, dataset, actor, other)
        if other['id'] == row['id']:
            raise HTTPException(422, 'Cannot link a case to itself')
        row['links'].append(base | {'case_id': other['id'], 'kind': 'related'})
    elif body.action == 'graph_view':
        row['graph_views'].append(
            base
            | {
                'as_of': body.as_of.isoformat() if body.as_of else None,
                'relationship_types': body.relationship_types,
                'hidden_nodes': body.hidden_nodes,
            }
        )
    row.update(
        revision=previous['revision'] + 1, recorded_at=now(), previous_checksum=previous['record_checksum']
    )
    row['event'] = base | {
        'action': body.action,
        'previous_status': previous['status'],
        'new_status': row['status'],
    }
    if not LeaseRepository(db).renew('investigation-financial:' + dataset, owner, 60):
        raise HTTPException(409, 'Investigation lease expired; no revision committed')
    return insert(db, 'investigation_versions', row, actor, 'investigation.' + body.action)


def transition(row: dict[str, Any], actor: AuthUser, body: CaseCommand) -> None:
    if body.status not in TRANSITIONS[row['status']]:
        raise HTTPException(409, 'This case lifecycle transition is not permitted')
    if body.status == 'investigator_assigned' and not row['investigator_id']:
        raise HTTPException(409, 'Assign an investigator and supervisor first')
    if body.status == 'response_requested' and not row['responses']:
        raise HTTPException(409, 'Record a response request first')
    if body.status == 'response_received' and not any(r['response'] for r in row['responses']):
        raise HTTPException(409, 'Record an actual simulated response first')
    if body.status in {'findings_drafted', 'supervisory_review', 'decision_recorded'} and not row['findings']:
        raise HTTPException(409, 'Record evidence-backed findings first')
    if body.status == 'decision_recorded' and (
        actor.id != row['supervisor_id']
        or row['review_status'] != 'approved'
        or any(
            not f['review'] or f['review']['status'] != 'approved'
            for f in row['findings']
            if f['id'] not in {n.get('previous_version') for n in row['findings']}
        )
    ):
        raise HTTPException(
            403, 'An independent assigned supervisor must approve current findings before a decision'
        )
    if body.status == 'decision_recorded':
        row['final_decision'] = {
            'actor_id': actor.id,
            'at': now(),
            'reason': body.reason,
            'evidence_ids': body.evidence_ids,
        }
    if body.status in CLOSED:
        if any(task['status'] not in {'completed', 'cancelled'} for task in row['tasks']):
            raise HTTPException(409, 'Complete or cancel outstanding tasks before closure')
        if any(
            sum(s['amount_paise'] for s in r['settlements']) < r['approved_paise'] for r in row['recoveries']
        ):
            raise HTTPException(409, 'Resolve recovery obligations before closure')
        row['closure_date'] = now()
    elif body.status in {'reopened', 'appealed'}:
        row['closure_date'] = None
    row['status'] = body.status


def finding_subject(row: dict[str, Any], finding: dict[str, Any]) -> dict[str, Any]:
    snapshot = next(
        (
            ev['snapshot']
            for ev in row['evidence']
            if ev['source']['kind'] + ':' + ev['source']['id'] == finding.get('financial_key')
        ),
        None,
    )
    if not snapshot or not snapshot.get('contractor_id'):
        raise HTTPException(422, 'Approved financial evidence must identify the responsible contractor')
    return snapshot


def include_source_scope(
    row: dict[str, Any], snapshot: dict[str, Any], kind: str, identity: str, access: dict[str, Any]
) -> None:
    department = identity if kind == 'departments' else snapshot.get('department_id')
    if department and not department_scope(access, department):
        raise HTTPException(403, 'Evidence source is outside your department grant')
    row['department_ids'] = sorted(
        set(row.get('department_ids', [row['department_id']])) | ({department} if department else set())
    )
    if not row.get('state_id') and snapshot.get('state_id'):
        row['state_id'] = snapshot['state_id']
    if not row.get('district_id') and snapshot.get('district_id'):
        row['district_id'] = snapshot['district_id']


def serialize(row: dict[str, Any], access: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(row)
    result.pop('_parts', None)
    privileged = bool(set(access['roles']) & {'director', 'senior_investigator', 'evidence_officer'})
    if not privileged:
        result['notes'] = [n for n in result['notes'] if n['classification'] != 'restricted']
        result['evidence'] = [ev for ev in result['evidence'] if ev['classification'] != 'restricted']
        if result.get('event', {}).get('action') == 'note':
            result['event'] = {k: v for k, v in result['event'].items() if k != 'reason'}
    return result


def financials(rows: list[dict[str, Any]]) -> dict[str, Any]:
    estimates: dict[str, dict[str, int]] = {'estimated': {}, 'under_investigation': {}}
    approved: dict[str, int] = {}
    for row in rows:
        latest = {(item['kind'], item['financial_key']): item for item in row['exposures']}
        for item in latest.values():
            # Maximum per explicitly shared financial key prevents correlated case sum inflation.
            values = estimates[item['kind']]
            values[item['financial_key']] = max(values.get(item['financial_key'], 0), item['amount_paise'])
        superseded = {f.get('previous_version') for f in row['findings']}
        for finding in row['findings']:
            if (
                finding['id'] not in superseded
                and finding['review']
                and finding['review']['status'] == 'approved'
                and finding['outcome'] == 'accounting_inconsistency'
                and finding['financial_impact_paise'] is not None
            ):
                key = checksum(sorted(finding['supporting_evidence']))
                # Evidence IDs are case-local; deduplicate money using canonical source keys.
                refs = [ev['source'] for ev in row['evidence'] if ev['id'] in finding['supporting_evidence']]
                key = finding.get('financial_key') or (
                    checksum(sorted((ref['kind'], ref['id']) for ref in refs)) if refs else key
                )
                approved[key] = max(approved.get(key, 0), finding['financial_impact_paise'])
    obligations = [item for row in rows for item in row['recoveries']]
    observed = {
        ev['source']['id']: abs(ev['snapshot']['amount_paise'])
        for row in rows
        for ev in row['evidence']
        if ev['source']['kind'] == 'transactions' and isinstance(ev['snapshot'].get('amount_paise'), int)
    }
    recovered = {
        entry['transaction_id']: entry['amount_paise']
        for item in obligations
        for entry in item['settlements']
    }
    return {
        'observed_transaction_value_paise': sum(observed.values()) if observed else None,
        'estimated_exposure_paise': sum(estimates['estimated'].values()) if estimates['estimated'] else None,
        'amount_under_investigation_paise': sum(estimates['under_investigation'].values())
        if estimates['under_investigation']
        else None,
        'verified_discrepancy_paise': sum(approved.values()) if approved else None,
        'established_loss_paise': None,
        'approved_recovery_paise': sum(r['approved_paise'] for r in obligations),
        'recovered_paise': sum(recovered.values()),
        'outstanding_recovery_paise': sum(r['approved_paise'] for r in obligations) - sum(recovered.values()),
        'notice': (
            'Estimates are not loss. Shared financial keys/source sets use '
            'maximum, not sum; recovery cash uses unique ledger IDs. '
            'Established loss is unavailable.'
        ),
    }


def analytics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return financials(rows) | {
        'open_cases': sum(r['status'] not in CLOSED for r in rows),
        'closed_cases': sum(r['status'] in CLOSED for r in rows),
        'unassigned_cases': sum(not r['investigator_id'] and r['status'] not in CLOSED for r in rows),
        'awaiting_review': sum(r['status'] == 'supervisory_review' for r in rows),
        'awaiting_responses': sum(r['status'] == 'response_requested' for r in rows),
        'reopened_cases': sum(r['status'] == 'reopened' for r in rows),
        'overdue_tasks': sum(
            t['due_date'] < business_today().isoformat() and t['status'] not in {'completed', 'cancelled'}
            for r in rows
            for t in r['tasks']
        ),
        'workload': dict(
            Counter(r['investigator_id'] or 'unassigned' for r in rows if r['status'] not in CLOSED)
        ),
        'categories': dict(Counter(r['category'] for r in rows)),
        'states': dict(Counter(r.get('state_id') or 'not_recorded' for r in rows)),
        'departments': dict(Counter(r['department_id'] for r in rows)),
        'financial_years': dict(
            Counter(
                str(date.fromisoformat(r['created_at'][:10]).year - (int(r['created_at'][5:7]) < 4))
                for r in rows
            )
        ),
    }
