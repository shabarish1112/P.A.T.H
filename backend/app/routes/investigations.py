"""Scoped investigation commands, lazy evidence tabs and synthetic report exports."""

import csv
import html
import io
import json
import os
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from pymongo.database import Database

from app.core.security import get_current_user
from app.government import investigations as service
from app.government.forensic_graph import graph
from app.government.workflows import audit
from app.repositories.base import get_database
from app.routes.governance import dataset
from app.schemas.auth import AuthUser
from app.schemas.investigations import CaseCommand, Grant, InvestigationCreate, LifecyclePolicy
from app.services import national_detection
from app.services.dataset_service import neutralize_csv_cell

router = APIRouter(prefix='/v1/investigations', tags=['Synthetic investigation management'])
Actor = Annotated[AuthUser, Depends(get_current_user)]
DB = Annotated[Database[Any], Depends(get_database)]


@router.get('/access')
def access(actor: Actor, db: DB) -> dict[str, Any]:
    selected = dataset(db)
    granted = service.grant(db, selected, actor.id)
    members = []
    if granted['roles'] or actor.role.value == 'admin':
        for row in db.investigation_grants.aggregate(
            [
                {'$match': {'dataset_id': selected}},
                {'$sort': {'id': 1, 'revision': -1}},
                {'$group': {'_id': '$id', 'row': {'$first': '$$ROOT'}}},
            ]
        ):
            member = row['row']
            if not member['roles']:
                continue
            if (
                actor.role.value != 'admin'
                and granted['departments']
                and member['departments']
                and not set(granted['departments']) & set(member['departments'])
            ):
                continue
            try:
                target = service.user(db, member['id'])
            except HTTPException as exc:
                if exc.status_code != 422:
                    raise
                continue
            members.append(
                {k: member[k] for k in ('id', 'roles', 'departments', 'revision')}
                | {'email': target['email']}
            )
    return {
        'actor_id': actor.id,
        'users': [
            {'id': str(u['_id']), 'email': u['email']}
            for u in db.users.find({'is_active': True}, {'email': 1}).limit(200)
        ]
        if actor.role.value == 'admin'
        else [],
        'dataset_id': selected,
        'grant': granted,
        'capabilities': sorted(service.capabilities(granted)),
        'members': members,
        'specialties': list(service.CAPABILITIES),
        'transitions': service.lifecycle_policy(db, selected)['transitions'],
        'policy_revision': service.lifecycle_policy(db, selected)['revision'],
        'permitted_transitions': {key: sorted(value) for key, value in service.TRANSITIONS.items()},
    }


@router.post('/access')
def grant(body: Grant, actor: Actor, db: DB) -> dict[str, Any]:
    return service.set_grant(db, dataset(db), actor, body)


@router.post('/policy')
def policy(body: LifecyclePolicy, actor: Actor, db: DB) -> dict[str, Any]:
    return service.set_policy(db, dataset(db), actor, body)


@router.get('/observations')
def observations(
    actor: Actor, db: DB, after: str = '', limit: int = Query(25, ge=1, le=100), channel: str = ''
) -> dict[str, Any]:
    selected = dataset(db)
    granted = service.grant(db, selected, actor.id)
    if (
        not service.capabilities(granted) & {'create', 'financial', 'research'}
        and actor.role.value != 'admin'
    ):
        raise HTTPException(403, 'An analytical investigation grant is required')
    scope: dict[str, Any] = {'dataset_id': selected, 'id': {'$gt': after}}
    if granted['departments']:
        scope['department_id'] = {'$in': granted['departments']}
    if channel:
        scope['channel'] = channel
    rows = list(db.financial_observations.find(scope, {'_id': 0}).sort('id', 1).limit(limit + 1))
    return {'items': rows[:limit], 'next_cursor': rows[limit - 1]['id'] if len(rows) > limit else None}


@router.get('/national-jobs')
def national_jobs(actor: Actor, db: DB) -> dict[str, Any]:
    if actor.role.value != 'admin':
        raise HTTPException(403, 'National processing is administered separately')
    return {
        'items': list(db.financial_detection_jobs.find({'dataset_id': dataset(db)}, {'_id': 0}).limit(20))
    }


@router.get('/hybrid-report')
def hybrid_report(actor: Actor, db: DB) -> dict[str, Any]:
    if actor.role.value != 'admin':
        raise HTTPException(403, 'Protected research results require the existing research administrator')
    return {
        'report': db.forensic_research_reports.find_one(
            {'dataset_id': dataset(db), 'benchmark_id': 'path-hybrid-confirmation-v2'}, {'_id': 0}
        )
    }


@router.post('/national-jobs', status_code=202)
def national_start(
    tasks: BackgroundTasks, actor: Actor, db: DB, cutoff: date = date(2026, 11, 26)
) -> dict[str, Any]:
    if actor.role.value != 'admin':
        raise HTTPException(403, 'National processing requires an administrator')
    if os.environ.get('VERCEL') == '1':
        raise HTTPException(
            409, 'National processing requires a persistent worker and disk; run it outside Vercel'
        )
    row = national_detection.start(db, dataset(db), cutoff)
    audit(db, actor, 'investigation.national_detection_requested', row['id'])
    tasks.add_task(national_detection.execute, db, row['id'])
    return row


def filtered(db: Database[Any], actor: AuthUser, values: dict[str, Any]) -> list[dict[str, Any]]:
    rows = service.visible(db, dataset(db), actor)
    filters = {key: value for key, value in values.items() if value not in ('', None)}
    if cutoff := filters.pop('as_of', None):
        rows = [
            service.current(db, dataset(db), row['id'], str(cutoff))
            for row in rows
            if row['created_at'][:10] <= str(cutoff)
        ]
    for key, value in filters.items():
        if key == 'q':
            rows = [r for r in rows if str(value).casefold() in (r['id'] + ' ' + r['title']).casefold()]
        elif key in {'contractor', 'agency', 'project'}:
            kind = {'contractor': 'contractors', 'agency': 'agencies', 'project': 'projects'}[key]
            rows = [r for r in rows if any(e['kind'] == kind and e['id'] == value for e in r['entities'])]
        elif key == 'financial_year':
            rows = [r for r in rows if int(r['created_at'][:4]) - (int(r['created_at'][5:7]) < 4) == value]
        elif key in {'min_exposure_paise', 'max_exposure_paise'}:
            rows = [
                r
                for r in rows
                if (amount := service.financials([r])['estimated_exposure_paise']) is not None
                and (amount >= value if key.startswith('min') else amount <= value)
            ]
        elif key == 'recovery_status':
            rows = [
                r
                for r in rows
                if (
                    'none'
                    if not r['recoveries']
                    else 'outstanding'
                    if service.financials([r])['outstanding_recovery_paise']
                    else 'completed'
                )
                == value
            ]
        else:
            rows = [r for r in rows if r.get(key) == value]
    return sorted(rows, key=lambda row: row['id'])


@router.get('')
def cases(
    actor: Actor,
    db: DB,
    limit: int = Query(25, ge=1, le=100),
    after: str = '',
    q: str = Query('', max_length=180),
    status: str = '',
    category: str = '',
    priority: str = '',
    investigator_id: str = '',
    department_id: str = '',
    state_id: str = '',
    district_id: str = '',
    contractor: str = '',
    agency: str = '',
    project: str = '',
    review_status: str = '',
    as_of: date | None = None,
    financial_year: int | None = Query(None, ge=1900, le=9997),
    min_exposure_paise: int | None = Query(None, ge=0),
    max_exposure_paise: int | None = Query(None, ge=0),
    recovery_status: Literal['none', 'outstanding', 'completed'] | None = None,
) -> dict[str, Any]:
    if (
        min_exposure_paise is not None
        and max_exposure_paise is not None
        and min_exposure_paise > max_exposure_paise
    ):
        raise HTTPException(422, 'Minimum exposure must not exceed maximum exposure')
    values = {k: v for k, v in locals().items() if k not in {'actor', 'db', 'limit', 'after'}}
    rows = filtered(db, actor, values)
    selected = [r for r in rows if r['id'] > after]
    return {
        'dataset_id': dataset(db),
        'summary': service.analytics(rows),
        'items': [
            {
                k: r[k]
                for k in (
                    'id',
                    'title',
                    'category',
                    'status',
                    'priority',
                    'revision',
                    'investigator_id',
                    'department_id',
                    'created_at',
                    'review_status',
                )
            }
            for r in selected[:limit]
        ],
        'next_cursor': selected[limit - 1]['id'] if len(selected) > limit else None,
    }


@router.post('', status_code=201)
def create(body: InvestigationCreate, actor: Actor, db: DB) -> dict[str, Any]:
    row = service.create(db, dataset(db), actor, body)
    return {'id': row['id'], 'revision': row['revision'], 'status': row['status']}


@router.get('/{identity}')
def detail(identity: str, actor: Actor, db: DB, as_of: date | None = None) -> dict[str, Any]:
    row = service.current(db, dataset(db), identity, as_of.isoformat() if as_of else '')
    granted = service.permit(db, dataset(db), actor, row)
    return {k: v for k, v in service.serialize(row, granted).items() if k not in service.PARTS} | {
        'financials': service.financials([row]),
        'transitions': service.lifecycle_policy(db, dataset(db))['transitions'][row['status']],
        'capabilities': sorted(service.capabilities(granted)),
        'watermark': service.WATERMARK,
    }


@router.post('/{identity}/commands')
def command(identity: str, body: CaseCommand, actor: Actor, db: DB) -> dict[str, Any]:
    row = service.command(db, dataset(db), actor, identity, body)
    return {'id': row['id'], 'revision': row['revision'], 'status': row['status']}


@router.get('/{identity}/parts/{part}')
def part(
    identity: str,
    part: str,
    actor: Actor,
    db: DB,
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    as_of: date | None = None,
) -> dict[str, Any]:
    row = service.current(db, dataset(db), identity, as_of.isoformat() if as_of else '', load_parts=False)
    granted = service.permit(db, dataset(db), actor, row)
    if part in service.PARTS:
        result = service.part_page(db, row, part, granted, offset, limit)
        if part == 'evidence':
            service.record_custody(db, row | {'evidence': result['items']}, actor, 'accessed')
        elif part == 'recoveries':
            result['items'] = [
                item
                | {
                    'recovered_paise': sum(entry['amount_paise'] for entry in item['settlements']),
                    'outstanding_paise': item['approved_paise']
                    - sum(entry['amount_paise'] for entry in item['settlements']),
                }
                for item in result['items']
            ]
        return result
    if part == 'custody':
        row['evidence'] = service.read_part(db, row, 'evidence')
    row = service.serialize(row, granted)
    if part == 'timeline':
        rows = list(
            db.investigation_versions.find(
                {'dataset_id': dataset(db), 'id': identity, 'revision': {'$lte': row['revision']}}, {'_id': 0}
            )
            .sort('revision', 1)
            .skip(offset)
            .limit(limit + 1)
        )
        items = [
            {
                'revision': item['revision'],
                'recorded_at': item['recorded_at'],
                'record_checksum': item['record_checksum'],
                'previous_checksum': item.get('previous_checksum'),
                'event': item['event']
                if not (
                    item['event']['action'] == 'note'
                    and not set(granted['roles']) & {'director', 'senior_investigator'}
                )
                else {
                    'action': 'confidential_note',
                    'actor_id': item['event']['actor_id'],
                    'at': item['event']['at'],
                },
            }
            for item in rows
        ]
    elif part == 'custody':
        items = list(
            db.investigation_custody.find(
                {
                    'dataset_id': row['dataset_id'],
                    'case_id': identity,
                    'evidence_id': {'$in': [ev['id'] for ev in row['evidence']]},
                },
                {'_id': 0},
            )
            .sort([('at', 1), ('id', 1)])
            .skip(offset)
            .limit(limit + 1)
        )
        return {'items': items[:limit], 'next_offset': offset + limit if len(items) > limit else None}
    else:
        raise HTTPException(422, 'Unsupported workspace section')
    return {
        'items': items[:limit],
        'next_offset': offset + limit if len(items) > limit else None,
    }


@router.get('/{identity}/graph')
def case_graph(
    identity: str, actor: Actor, db: DB, contractor: str, as_of: date, relationship: str = ''
) -> dict[str, Any]:
    row = service.current(db, dataset(db), identity)
    service.permit(db, dataset(db), actor, row)
    if contractor not in {e['id'] for e in row['entities'] if e['kind'] == 'contractors'}:
        raise HTTPException(422, 'Choose a contractor explicitly related to the case')
    result = graph(db, dataset(db), contractor, as_of.isoformat(), 50)
    if relationship:
        result['edges'] = [edge for edge in result['edges'] if edge['relationship'] == relationship]
    result['notice'] = (
        'Stored relationship context only; connected entities are not automatically investigation subjects.'
    )
    return result


@router.get('/{identity}/reports/{format}')
def report(
    identity: str,
    format: Literal['html', 'csv'],
    actor: Actor,
    db: DB,
    report_type: Literal[
        'preliminary',
        'financial',
        'contractor',
        'project',
        'agency',
        'procurement',
        'multi_entity',
        'evidence',
        'findings',
        'closure',
        'recovery',
    ] = 'preliminary',
) -> Response:
    row = service.current(db, dataset(db), identity)
    access = service.permit(db, dataset(db), actor, row)
    visible = service.serialize(row, access)
    for ev in visible['evidence']:
        if service.checksum(ev['snapshot']) != ev['content_checksum']:
            raise HTTPException(409, 'Evidence integrity mismatch; report cannot be exported')
    if report_type == 'closure' and row['status'] not in service.CLOSED:
        raise HTTPException(409, 'Closure reports require a closed case')
    service.record_custody(db, visible, actor, 'exported')
    content = {
        'designation': service.WATERMARK,
        'report_type': report_type,
        'identity': {
            k: row[k]
            for k in (
                'id',
                'dataset_id',
                'title',
                'description',
                'category',
                'revision',
                'status',
                'review_status',
                'created_at',
            )
        },
        'methodology': (
            'Source-linked synthetic investigation. Accounting observations, '
            'estimates and approved findings remain distinct. No model '
            'establishes misconduct.'
        ),
        'entities': visible['entities'],
        'financial_exposure': service.financials([row]),
        'evidence_inventory': [
            {k: v for k, v in ev.items() if k != 'snapshot'} for ev in visible['evidence']
        ],
        'responses': visible['responses'],
        'findings': visible['findings'],
        'recovery': visible['recoveries'],
        'limitations': (
            'Internal synthetic demonstration, not legally certified forensic '
            'custody or an official investigation. Source snapshots prove '
            'stored-content integrity, not authenticity.'
        ),
        'generated_at': service.now(),
        'case_checksum': row['record_checksum'],
        'decision_history': [
            {'revision': version['revision'], 'at': version['recorded_at'], 'event': version['event']}
            for version in db.investigation_versions.find(
                {
                    'dataset_id': dataset(db),
                    'id': identity,
                    'event.action': {'$in': ['transition', 'finding_review']},
                },
                {'_id': 0},
            ).sort('revision', 1)
        ],
    }
    audit(db, actor, 'investigation.report_export', identity)
    headers = {
        'Cache-Control': 'private, no-store',
        'Content-Disposition': f'attachment; filename="synthetic-{identity}-{report_type}.{format}"',
        'X-Content-Type-Options': 'nosniff',
    }
    if format == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Section', 'Synthetic investigation record'])
        for section, value in content.items():
            writer.writerow([section, neutralize_csv_cell(json.dumps(value, default=str))])
        return Response(output.getvalue(), media_type='text/csv', headers=headers)
    sections = ''.join(
        f'<section><h2>{html.escape(key.replace("_", " ").title())}</h2>'
        + render_report_value(value, key)
        + '</section>'
        for key, value in content.items()
    )
    rendered = (
        (
            '<!doctype html><html lang="en"><meta '
            'charset="utf-8"><title>Synthetic investigation '
            'report</title><style>body{font:14px '
            'system-ui;max-width:960px;margin:40px '
            'auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}section{break-inside:avoid}'
            'dl>div{display:grid;grid-template-columns:30% 1fr;gap:12px;'
            'border-bottom:1px solid #ddd;padding:8px}'
            'dt{font-weight:600}dd{margin:0;overflow-wrap:anywhere}li{margin-bottom:12px}'
            'header{border-bottom:2px solid #444;padding:16px}button{padding:12px}'
            '@media print{button{display:none}}</style><header><h1>P.A.T.H. Investigation report</h1><p>'
        )
        + html.escape(service.WATERMARK)
        + '</p></header><button onclick="window.print()">Print / save as PDF</button>'
        + sections
        + '</html>'
    )
    return Response(rendered, media_type='text/html', headers=headers)


def render_report_value(value: Any, name: str = '') -> str:
    if value is None:
        return '<span>Unavailable / not recorded</span>'
    if isinstance(value, list):
        return (
            '<ol>' + ''.join('<li>' + render_report_value(item) + '</li>' for item in value) + '</ol>'
            if value
            else '<p>None recorded</p>'
        )
    if isinstance(value, dict):
        return (
            '<dl>'
            + ''.join(
                '<div><dt>'
                + html.escape(key.replace('_', ' ').title())
                + '</dt><dd>'
                + render_report_value(item, key)
                + '</dd></div>'
                for key, item in value.items()
            )
            + '</dl>'
        )
    return html.escape(
        f'₹{value / 100:,.2f}' if name.endswith('_paise') and isinstance(value, int) else str(value)
    )
