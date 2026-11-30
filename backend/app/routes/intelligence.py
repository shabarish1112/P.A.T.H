"""Financial intelligence routes, exports and protected point-in-time features."""

import csv
import io
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pymongo.database import Database

from app.core.security import require_role
from app.government import analysis
from app.government.accounting import payment_analysis
from app.government.features import FEATURE_VERSION, feature_snapshot
from app.government.finance import VERSION, FinancialIntelligence, metric_registry
from app.government.history import historical_scope
from app.government.reconciliation import reconcile, review_exception
from app.government.workflows import audit, create_document, source_entity, visible_scope
from app.repositories.base import get_database
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.governance import DocumentCreate
from app.schemas.intelligence import ExceptionReview, FinancialFilters, RiskRules, SnapshotRequest
from app.services.dataset_service import neutralize_csv_cell

router = APIRouter(prefix='/v1/intelligence', tags=['Financial intelligence'])
Reader = Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))]
Writer = Annotated[AuthUser, Depends(require_role(Role.reviewer, Role.admin))]
Admin = Annotated[AuthUser, Depends(require_role(Role.admin))]
DB = Annotated[Database[Any], Depends(get_database)]
Filters = Annotated[FinancialFilters, Query()]
MODULES = {
    'executive',
    'expenditure',
    'budgets',
    'fund-flow',
    'contractors',
    'procurement',
    'project-performance',
    'payments',
    'reconciliation',
    'relationships',
    'risk',
    'data-quality',
}


def calculate(service: FinancialIntelligence, module: str) -> dict[str, Any]:
    if module not in ('expenditure', 'fund-flow', 'data-quality') and (
        service.filters.payment_status or service.filters.transaction_type
    ):
        raise HTTPException(
            422, ('Payment-status and transaction-type filters apply to cash expenditure, not this module')
        )
    if module == 'executive':
        budget = service.budget()
        payments = payment_analysis(service)['metrics']
        return {
            'metrics': budget
            | {
                'outstanding_certified_paise': payments.get('outstanding_paise'),
                'completed_projects': service.db.ecosystem_projects.count_documents(
                    service.scope('projects') | {'status': 'completed'}
                ),
                'delayed_projects': None,
            },
            'basis': (
                'Recorded allocations, releases, approved awards, '
                'certified work and settled cash are distinct.'
            ),
            'missing': ['revised_appropriation', 'verified_schedule_delays'],
            'notice': 'Cash utilization alone does not establish project performance.',
        }
    if module == 'expenditure':
        return {
            'metrics': service.expenditure(),
            'ranking': service.ranking(),
            **service.evidence('transactions'),
        }
    if module == 'budgets':
        return {'metrics': service.budget(), **service.evidence('budgets')}
    if module == 'fund-flow':
        return analysis.fund_flow(service)
    if module == 'contractors':
        return analysis.contractor_finance(service)
    if module == 'procurement':
        return analysis.procurement(service)
    if module == 'project-performance':
        return analysis.project_performance(service)
    if module == 'payments':
        return payment_analysis(service)
    if module == 'reconciliation':
        return reconcile(service)
    if module == 'relationships':
        return analysis.relationships(service)
    if module == 'risk':
        return analysis.risk(service)
    if module == 'data-quality':
        return {
            'metrics': {
                'source_transactions': service.db.ecosystem_financial_transactions.count_documents(
                    service.scope('transactions')
                ),
                'eligible_settled_transactions': service.expenditure()['eligible_transactions'],
            },
            'unsupported_fields': [
                'contractual_due_date',
                'original_and_revised_budget',
                'actual_project_cost',
                'amendment_history',
            ],
            'notice': 'Missing evidence is not replaced by zero. Ground truth is excluded.',
        }
    raise HTTPException(404, 'Unknown intelligence module')


def envelope(service: FinancialIntelligence) -> dict[str, Any]:
    dataset = service.db.ecosystem_datasets.find_one({'id': service.dataset_id}, {'_id': 0}) or {}
    return {
        'dataset_id': service.dataset_id,
        'calculation_version': VERSION,
        'filters': service.filters.model_dump(mode='json'),
        'generated_at': datetime.now(UTC).isoformat(),
        'simulation_cutoff': dataset.get('manifest', {}).get('cutoff'),
        'designation': 'SYNTHETIC DEMONSTRATION — NOT AN OFFICIAL GOVERNMENT REPORT.',
    }


@router.get('/metrics')
def metrics(actor: Reader) -> dict[str, Any]:
    return {
        'version': VERSION,
        'items': metric_registry(),
        'filter_schema': FinancialFilters.model_json_schema(),
    }


@router.get('/options')
def filter_options(actor: Reader, db: DB, filters: Filters) -> dict[str, Any]:
    service = FinancialIntelligence(db, filters)
    query: dict[str, Any] = {'dataset_id': service.dataset_id}
    if filters.state_id:
        query['state_id'] = filters.state_id
    if filters.district_id:
        query['district_id'] = filters.district_id
    regions = list(
        db.ecosystem_geographic_regions.find(
            query, {'_id': 0, 'id': 1, 'name': 1, 'entity_type': 1, 'state_id': 1, 'district_id': 1}
        )
        .sort('id', 1)
        .limit(3000)
    )
    return {
        'dataset_id': service.dataset_id,
        'geography': regions,
        'sectors': db.ecosystem_projects.distinct('sector', {'dataset_id': service.dataset_id}),
        'departments': list(
            db.ecosystem_government_organizations.find(
                {'dataset_id': service.dataset_id, 'organization_type': 'department'},
                {'_id': 0, 'id': 1, 'name': 1},
            ).limit(1000)
        ),
        'notice': 'Geography is curated/synthetic reference data, not complete official LGD coverage.',
    }


@router.get('/evidence/{kind}')
def evidence(kind: str, actor: Reader, db: DB, filters: Filters) -> dict[str, Any]:
    service = FinancialIntelligence(db, filters)
    return envelope(service) | service.evidence(kind)


@router.get('/document-chain/{transaction_id}')
def document_chain(transaction_id: str, actor: Reader, db: DB, filters: Filters) -> dict[str, Any]:
    service = FinancialIntelligence(db, filters)
    transaction = source_entity(db, str(service.dataset_id), 'transactions', transaction_id)
    if not db.ecosystem_financial_transactions.find_one(
        service.scope('transactions') | {'id': transaction_id}
    ):
        raise HTTPException(404, 'Transaction is outside the selected analytical scope')
    nodes: list[dict[str, Any]] = [{'kind': 'transactions', 'record': transaction}]
    missing = []
    current = transaction
    for kind, field in [
        ('payments', 'payment_id'),
        ('invoices', 'invoice_id'),
        ('measurements', 'measurement_id'),
        ('contracts', 'contract_id'),
        ('tenders', 'tender_id'),
        ('projects', 'project_id'),
    ]:
        identity = current.get(field) or transaction.get(field)
        if not identity:
            for node in reversed(nodes):
                identity = node['record'].get(field)
                if identity:
                    break
        if not identity:
            missing.append({'kind': kind, 'reason': 'No stored source reference'})
            continue
        try:
            current = source_entity(db, str(service.dataset_id), kind, identity)
        except HTTPException as error:
            if error.status_code != 422:
                raise
            missing.append({'kind': kind, 'reason': 'Stored reference has no matching source record'})
            continue
        if current.get('effective_from', '') > service.cutoff.isoformat() or (
            filters.known_as_of and current.get('recorded_at', '') > filters.known_as_of.isoformat()
        ):
            missing.append({'kind': kind, 'reason': 'Source evidence is unavailable at the selected cutoff'})
            continue
        nodes.append({'kind': kind, 'record': current})
    documents = []
    for node in nodes:
        query = (
            visible_scope(db, service.dataset_id)
            | historical_scope(filters.as_of, filters.known_as_of)
            | {
                'entity_type': node['kind'],
                'entity_id': node['record']['id'],
            }
        )
        if actor.role == Role.analyst:
            query['access_classification'] = 'public'
        documents += list(
            db.ecosystem_document_versions.find(query, {'_id': 0, 'body': 0}).sort('revision', -1).limit(20)
        )
    return {
        'dataset_id': service.dataset_id,
        'nodes': nodes,
        'documents': documents,
        'missing': missing,
        'notice': (
            'Source relationships are actual stored references. '
            'Authorization/work-order/sanction documents may be absent.'
        ),
    }


@router.post('/document-chain/{transaction_id}/prepare', status_code=201)
def prepare_document_chain(transaction_id: str, actor: Writer, db: DB, filters: Filters) -> dict[str, Any]:
    """Generate draft synthetic summaries from stored source records, never fabricate approval evidence."""
    import json
    from datetime import date

    chain = document_chain(transaction_id, actor, db, filters)
    categories = {
        'transactions': ['payment_authorization'],
        'payments': ['payment_authorization'],
        'invoices': ['invoice'],
        'measurements': ['measurement'],
        'contracts': ['agreement', 'work_order'],
        'tenders': ['tender_notice'],
        'projects': ['technical_sanction'],
    }
    documents = []
    for node in chain['nodes']:
        record = node['record']
        for category in categories[node['kind']]:
            existing = db.ecosystem_document_versions.find_one(
                {
                    'dataset_id': chain['dataset_id'],
                    'entity_type': node['kind'],
                    'entity_id': record['id'],
                    'category': category,
                },
                {'_id': 0, 'body': 0},
                sort=[('revision', -1)],
            )
            if existing:
                documents.append(existing)
                continue
            document = create_document(
                db,
                chain['dataset_id'],
                actor,
                DocumentCreate(
                    entity_type=node['kind'],
                    entity_id=record['id'],
                    category=category,
                    title=f'Synthetic {category.replace("_", " ")} source summary',
                    body=(
                        'Generated summary of the linked synthetic source record. '
                        'This is not an independent authorization or approval.\n\n'
                        + json.dumps(record, sort_keys=True, indent=2, default=str)
                    ),
                    issue_date=date.fromisoformat(record['effective_from']),
                ),
            )
            document.pop('body', None)
            documents.append(document)
    return {
        'dataset_id': chain['dataset_id'],
        'documents': documents,
        'notice': (
            'Draft synthetic source summaries; '
            'no independent approval or government verification is asserted.'
        ),
    }


@router.post('/features', status_code=201)
def create_feature(body: SnapshotRequest, actor: Writer, db: DB) -> dict[str, Any]:
    row = feature_snapshot(db, body)
    audit(db, actor, 'features.snapshot_created', row['id'])
    return row


@router.post('/risk/rules', status_code=201)
def save_risk_rules(body: RiskRules, actor: Admin, db: DB) -> dict[str, Any]:
    from pymongo.errors import DuplicateKeyError

    from app.government.workflows import business_today

    service = FinancialIntelligence(db, FinancialFilters())
    previous = db.intelligence_risk_rules.find_one(
        {'dataset_id': service.dataset_id}, sort=[('revision', -1)]
    )
    revision = previous['revision'] if previous else 0
    if body.expected_revision != revision:
        raise HTTPException(409, 'Risk rules changed; refresh before saving')
    if body.effective_from > business_today():
        raise HTTPException(422, 'A research policy cannot be effective after today')
    db.intelligence_risk_rules.create_index([('dataset_id', 1), ('revision', 1)], unique=True)
    db.intelligence_risk_rules.create_index([('dataset_id', 1), ('version', 1)], unique=True)
    row = body.model_dump(mode='json', exclude={'expected_revision'}) | {
        'dataset_id': service.dataset_id,
        'revision': revision + 1,
        'recorded_at': business_today().isoformat(),
        'actor_id': actor.id,
        'designation': 'Configurable research assumptions, not validated regulatory standards',
    }
    audit(db, actor, 'risk.rules_requested', body.version)
    try:
        db.intelligence_risk_rules.insert_one(dict(row))
    except DuplicateKeyError as error:
        raise HTTPException(409, 'A rule version/revision already exists') from error
    return row


@router.post('/risk/assess', status_code=201)
def save_risk_assessment(actor: Writer, db: DB, filters: Filters) -> dict[str, Any]:
    import hashlib
    import json

    from pymongo.errors import DuplicateKeyError

    service = FinancialIntelligence(db, filters)
    result = analysis.risk(service)
    scope = filters.model_dump(mode='json', exclude={'limit', 'after'})
    scope_key = hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()
    content = {'dataset_id': service.dataset_id, 'scope': scope, **result}
    identity = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
    previous = db.intelligence_risk_assessments.find_one(
        {'dataset_id': service.dataset_id, 'scope_key': scope_key}, sort=[('calculated_at', -1)]
    )
    row = content | {
        'id': identity,
        'scope_key': scope_key,
        'review_status': 'pending',
        'previous_assessment': previous['id'] if previous and previous['id'] != identity else None,
        'calculated_at': datetime.now(UTC).isoformat(),
        'actor_id': actor.id,
        'calculation_version': VERSION,
    }
    db.intelligence_risk_assessments.create_index([('dataset_id', 1), ('id', 1)], unique=True)
    audit(db, actor, 'risk.assessment_requested', identity)
    try:
        db.intelligence_risk_assessments.insert_one(dict(row))
    except DuplicateKeyError:
        return (
            db.intelligence_risk_assessments.find_one(
                {'dataset_id': service.dataset_id, 'id': identity}, {'_id': 0}
            )
            or row
        )
    return row


@router.get('/features')
def list_features(actor: Writer, db: DB, filters: Filters) -> dict[str, Any]:
    service = FinancialIntelligence(db, filters)
    allowed = {
        'dataset_id',
        'limit',
        'after',
        'as_of',
        'known_as_of',
        'date_from',
        'date_to',
        'financial_year',
        'calendar_year',
        'month',
        'quarter',
        'contractor_id',
        'project_id',
        'agency_id',
    }
    unsupported = set(filters.model_dump(exclude_defaults=True, exclude_none=True)) - allowed
    if unsupported:
        raise HTTPException(
            422, 'Feature catalogue does not apply these filters: ' + ', '.join(sorted(unsupported))
        )
    query: dict[str, Any] = {'dataset_id': service.dataset_id, 'feature_version': FEATURE_VERSION}
    query['observation_date'] = service.scope('transactions')['effective_from']
    if filters.known_as_of:
        query['known_as_of'] = {'$lte': filters.known_as_of.isoformat()}
    selectors = [
        (field, kind)
        for field, kind in [
            ('contractor_id', 'contractors'),
            ('project_id', 'projects'),
            ('agency_id', 'agencies'),
        ]
        if getattr(filters, field)
    ]
    if len(selectors) > 1:
        raise HTTPException(422, 'Feature catalogue accepts one exact entity selector at a time')
    if selectors:
        field, kind = selectors[0]
        query.update(entity_type=kind, entity_id=getattr(filters, field))
    if filters.month or filters.quarter:
        months = (
            [filters.month]
            if filters.month
            else list(range((int(filters.quarter or 1) - 1) * 3 + 1, int(filters.quarter or 1) * 3 + 1))
        )
        query['$expr'] = {'$in': [{'$toInt': {'$substr': ['$observation_date', 5, 2]}}, months]}
    if filters.after:
        query['id'] = {'$gt': filters.after}
    rows = list(
        db.intelligence_feature_snapshots.find(query, {'_id': 0}).sort('id', 1).limit(filters.limit + 1)
    )
    return {
        'dataset_id': service.dataset_id,
        'items': rows[: filters.limit],
        'next_cursor': rows[filters.limit - 1]['id'] if len(rows) > filters.limit else None,
        'basis': 'Observation dates and exact feature entities, not project-geographic cohorts.',
    }


@router.get('/features/export')
def export_features(actor: Writer, db: DB, filters: Filters) -> Response:
    import json

    result = list_features(actor, db, filters)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ['SYNTHETIC POINT-IN-TIME FEATURES', result['dataset_id'], 'Bounded current feature page']
    )
    writer.writerow(
        [
            'Entity type',
            'Entity ID',
            'Observation date',
            'Known as of',
            'Feature version',
            'Values',
            'Lineage',
        ]
    )
    for row in result['items']:
        writer.writerow(
            [
                neutralize_csv_cell(row[key])
                for key in ('entity_type', 'entity_id', 'observation_date', 'known_as_of', 'feature_version')
            ]
            + [json.dumps(row['values']), json.dumps(row['source_lineage'])]
        )
    audit(db, actor, 'features.export', result['dataset_id'])
    return Response(
        output.getvalue(),
        media_type='text/csv',
        headers={
            'Content-Disposition': 'attachment; filename="synthetic-feature-page.csv"',
            'Cache-Control': 'private, no-store',
        },
    )


@router.post('/reconciliation/scan')
def scan(actor: Writer, db: DB, filters: Filters) -> dict[str, Any]:
    return reconcile(FinancialIntelligence(db, filters), actor)


@router.post('/reconciliation/{identity}/review')
def review(identity: str, body: ExceptionReview, actor: Writer, db: DB) -> dict[str, Any]:
    return review_exception(FinancialIntelligence(db, FinancialFilters()), identity, body, actor)


@router.get('/{module}/export')
def export(module: str, actor: Reader, db: DB, filters: Filters) -> Response:
    service = FinancialIntelligence(db, filters)
    result = envelope(service) | calculate(service, module)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['SYNTHETIC DEMONSTRATION', module, service.dataset_id, VERSION, result['generated_at']])
    writer.writerow(['Selected filters', str(result['filters'])])
    writer.writerow(['Section', 'Field / record', 'Value'])
    import json

    for section, value in result.items():
        if isinstance(value, dict):
            for key, item in value.items():
                writer.writerow(
                    [
                        section,
                        neutralize_csv_cell(key),
                        item
                        if isinstance(item, (int, float))
                        else neutralize_csv_cell(json.dumps(item, default=str)),
                    ]
                )
        elif isinstance(value, list):
            for row in value:
                writer.writerow([section, '', neutralize_csv_cell(json.dumps(row, default=str))])
    audit(db, actor, 'intelligence.export', str(service.dataset_id))
    return Response(
        output.getvalue(),
        media_type='text/csv',
        headers={
            'Content-Disposition': f'attachment; filename="synthetic-{module}.csv"',
            'Cache-Control': 'private, no-store',
            'X-Evidence-Scope': 'bounded-page; summary-metrics-cover-full-filter-scope',
        },
    )


@router.get('/{module}/report')
def document_report(module: str, actor: Reader, db: DB, filters: Filters) -> Response:
    import json
    from html import escape

    service = FinancialIntelligence(db, filters)
    data = envelope(service) | calculate(service, module)
    sections = []
    for section, value in data.items():
        sections.append(
            f'<section><h2>{escape(section.replace("_", " "))}</h2>'
            f'<pre>{escape(json.dumps(value, indent=2, ensure_ascii=False, default=str))}</pre></section>'
        )
    definitions = escape(json.dumps(metric_registry(), indent=2, ensure_ascii=False))
    html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Synthetic financial intelligence: {escape(module)}</title>'
        '<style>body{font-family:ui-sans-serif,system-ui,sans-serif;max-width:1000px;'
        'margin:32px auto;padding:16px;'
        'line-height:1.5}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}'
        'section{border-top:1px solid #777;padding:12px 0}h2{font-size:18px}</style></head><body>'
        f'<h1>Synthetic financial intelligence: {escape(module)}</h1>'
        '<p>SYNTHETIC DEMONSTRATION — NOT AN OFFICIAL GOVERNMENT REPORT.</p>'
        '<p>Summary metrics cover the selected scope. Supporting records are the bounded current page. '
        'Unavailable inputs are not replaced by zero. Print this document to export a PDF.</p>'
        + ''.join(sections)
        + '<details><summary>Financial metric definitions and limitations</summary>'
        f'<pre>{definitions}</pre></details></body></html>'
    )
    audit(db, actor, 'intelligence.document_export', service.dataset_id)
    return Response(
        html,
        media_type='text/html',
        headers={
            'Content-Disposition': f'attachment; filename="synthetic-{module}-report.html"',
            'Cache-Control': 'private, no-store',
            'X-Content-Type-Options': 'nosniff',
        },
    )


@router.get('/{module}')
def intelligence(module: str, actor: Reader, db: DB, filters: Filters) -> dict[str, Any]:
    if module not in MODULES:
        raise HTTPException(404, 'Unknown intelligence module')
    service = FinancialIntelligence(db, filters)
    return envelope(service) | calculate(service, module)
