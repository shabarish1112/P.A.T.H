"""Integrated synthetic forensic research; protected evaluation is admin-only."""

import os
from datetime import date
from typing import Annotated, Any

import numpy as np
from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.security import require_role
from app.government.forensic_features import SCHEMAS, VERSION
from app.government.forensic_graph import graph
from app.government.workflows import audit
from app.ml.forensic_evaluation import evaluate
from app.repositories.base import get_database
from app.routes.governance import dataset
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.forensics import AlertReview, ResearchRun, ThresholdChange
from app.services import forensic_service as service

router = APIRouter(prefix='/v1/forensics', tags=['Synthetic forensic research'])
DB = Annotated[Database[Any], Depends(get_database)]
Reader = Annotated[AuthUser, Depends(require_role(Role.admin, Role.reviewer, Role.analyst))]
Writer = Annotated[AuthUser, Depends(require_role(Role.admin, Role.reviewer))]
Admin = Annotated[AuthUser, Depends(require_role(Role.admin))]


def one(db: Database[Any], collection: str, identity: str) -> dict[str, Any]:
    row = db[collection].find_one({'dataset_id': dataset(db), 'id': identity}, {'_id': 0})
    if not row:
        raise HTTPException(404, 'Record unavailable in the selected dataset')
    return row


@router.get('/schemas')
def schemas(actor: Reader, db: DB) -> dict[str, Any]:
    return {
        'dataset_id': dataset(db),
        'version': VERSION,
        'schemas': SCHEMAS,
        'algorithms': ['if', 'eif', 'dif', 'statistical'],
        'execution_device': 'cpu',
        'notice': service.NOTICE,
    }


@router.post('/jobs', status_code=202)
def start(body: ResearchRun, tasks: BackgroundTasks, actor: Admin, db: DB) -> dict[str, Any]:
    if os.environ.get('VERCEL') == '1':
        raise HTTPException(
            409, 'Research training requires a persistent worker and artifact storage; run it outside Vercel'
        )
    row = service.create_job(db, dataset(db), body, actor)
    tasks.add_task(service.execute, db, row['id'], actor)
    return row


@router.get('/jobs')
def jobs(actor: Admin, db: DB) -> dict[str, Any]:
    return {
        'items': list(
            db.forensic_jobs.find({'dataset_id': dataset(db)}, {'_id': 0}).sort('created_at', -1).limit(25)
        )
    }


@router.get('/jobs/{identity}')
def job(identity: str, actor: Admin, db: DB) -> dict[str, Any]:
    return one(db, 'forensic_jobs', identity)


@router.post('/jobs/{identity}/cancel')
def cancel(identity: str, actor: Admin, db: DB) -> dict[str, Any]:
    row = one(db, 'forensic_jobs', identity)
    if row['status'] not in ('queued', 'running'):
        raise HTTPException(409, 'Job has already finished')
    audit(db, actor, 'forensics.cancel_requested', identity)
    db.forensic_jobs.update_one(
        {'dataset_id': row['dataset_id'], 'id': identity}, {'$set': {'cancel_requested': True}}
    )
    return {'status': 'cancellation requested; stops at the next safe checkpoint'}


@router.get('/models')
def models(
    actor: Reader, db: DB, entity_type: str | None = None, limit: int = Query(25, ge=1, le=100)
) -> dict[str, Any]:
    scope = {'dataset_id': dataset(db)}
    if entity_type:
        scope['entity_type'] = entity_type
    rows = list(db.forensic_models.find(scope, {'_id': 0}).sort('registered_at', -1).limit(limit))
    activations = list(
        db.forensic_activations.find({'dataset_id': scope['dataset_id']}, {'_id': 0})
        .sort('revision', -1)
        .limit(100)
    )
    active: dict[str, str] = {}
    for row in activations:
        active.setdefault(row['entity_type'], row['model_id'])
    for row in rows:
        promotion = db.forensic_promotions.find_one(
            {'dataset_id': row['dataset_id'], 'model_id': row['id'], 'passed': True}
        )
        row['promotion_eligible'] = bool(
            promotion and promotion.get('artifact_checksum') == row['artifact_checksum']
        )
        row['active'] = active.get(row['entity_type']) == row['id'] and row['promotion_eligible']
    return {'dataset_id': scope['dataset_id'], 'items': rows, 'notice': service.NOTICE}


@router.get('/features')
def features(
    actor: Writer,
    db: DB,
    entity_type: str = 'transactions',
    limit: int = Query(25, ge=1, le=100),
    after: str = '',
) -> dict[str, Any]:
    query: dict[str, Any] = {
        'dataset_id': dataset(db),
        'feature_version': VERSION,
        'entity_type': entity_type,
    }
    if after:
        query['id'] = {'$gt': after}
    rows = list(db.forensic_features.find(query, {'_id': 0}).sort('id', 1).limit(limit + 1))
    return {'items': rows[:limit], 'next_cursor': rows[limit - 1]['id'] if len(rows) > limit else None}


@router.post('/models/{identity}/activate')
def activate(identity: str, actor: Admin, db: DB) -> dict[str, Any]:
    model = one(db, 'forensic_models', identity)
    if model['status'] != 'research_evaluated':
        raise HTTPException(409, 'Model has not completed research evaluation')
    promotion = db.forensic_promotions.find_one(
        {'dataset_id': model['dataset_id'], 'model_id': identity, 'passed': True}
    )
    latest_threshold = db.forensic_thresholds.find_one(
        {'dataset_id': model['dataset_id'], 'model_id': identity}, sort=[('revision', -1)]
    )
    if not promotion or promotion.get('artifact_checksum') != model['artifact_checksum'] or latest_threshold:
        raise HTTPException(
            409,
            'Promotion blocked: locked benchmark quality/coverage gates have not passed '
            'for this unchanged artifact and threshold',
        )
    service.load_artifact(model)
    scope = {'dataset_id': model['dataset_id'], 'entity_type': model['entity_type']}
    previous = db.forensic_activations.find_one(scope, {'_id': 0}, sort=[('revision', -1)])
    row = scope | {
        'model_id': identity,
        'previous_model_id': previous['model_id'] if previous else None,
        'revision': previous['revision'] + 1 if previous else 1,
        'recorded_at': service.now(),
        'actor_id': actor.id,
        'approval': 'authorized synthetic research activation',
    }
    audit(db, actor, 'forensics.activation_requested', identity)
    try:
        db.forensic_activations.insert_one(dict(row))
    except DuplicateKeyError as error:
        raise HTTPException(409, 'Activation changed; refresh before retrying') from error
    return row


@router.get('/activations')
def activations(actor: Reader, db: DB) -> dict[str, Any]:
    return {
        'items': list(
            db.forensic_activations.find({'dataset_id': dataset(db)}, {'_id': 0})
            .sort('recorded_at', -1)
            .limit(100)
        )
    }


@router.post('/models/{identity}/inference', status_code=202)
def inference(identity: str, tasks: BackgroundTasks, actor: Admin, db: DB) -> dict[str, Any]:
    model = one(db, 'forensic_models', identity)
    row = service.create_job(
        db, model['dataset_id'], ResearchRun.model_validate(model['configuration']), actor
    )
    db.forensic_jobs.update_one({'id': row['id']}, {'$set': {'kind': 'inference', 'model_id': identity}})
    tasks.add_task(service.execute_inference, db, row['id'], model, actor)
    return row | {'kind': 'inference', 'model_id': identity}


@router.post('/models/{identity}/threshold')
def threshold(identity: str, body: ThresholdChange, actor: Admin, db: DB) -> dict[str, Any]:
    model = one(db, 'forensic_models', identity)
    if model.get('benchmark_id') and body.apply:
        raise HTTPException(
            409,
            'Locked research threshold cannot change after final evaluation; '
            'preview validation only or create a new benchmark/model version',
        )
    artifact = service.load_artifact(model)
    scope = {'dataset_id': model['dataset_id'], 'model_id': identity}
    previous = db.forensic_thresholds.find_one(scope, {'_id': 0}, sort=[('revision', -1)])
    revision = previous['revision'] if previous else 0
    if revision != body.expected_revision:
        raise HTTPException(409, 'Threshold revision changed; refresh before applying')
    value = body.percentile / 100
    result = evaluate(
        None, np.asarray(artifact['scores']['validation']), value, model['configuration']['top_k']
    )
    row = scope | {
        'revision': revision + 1,
        'threshold': value,
        'percentile': body.percentile,
        'reason': body.reason,
        'recorded_at': service.now(),
        'actor_id': actor.id,
        'validation_preview': result,
    }
    if body.apply:
        audit(db, actor, 'forensics.threshold_changed', identity)
        try:
            db.forensic_thresholds.insert_one(dict(row))
        except DuplicateKeyError as error:
            raise HTTPException(409, 'Concurrent threshold change') from error
    return row | {
        'applied': body.apply,
        'notice': 'Validation preview only; test labels do not select this threshold.',
    }


@router.get('/models/{identity}/thresholds')
def thresholds(identity: str, actor: Admin, db: DB) -> dict[str, Any]:
    model = one(db, 'forensic_models', identity)
    return {
        'items': list(
            db.forensic_thresholds.find({'dataset_id': model['dataset_id'], 'model_id': identity}, {'_id': 0})
            .sort('revision', -1)
            .limit(100)
        )
    }


@router.post('/models/{identity}/evaluate')
def evaluate_model(identity: str, actor: Admin, db: DB) -> dict[str, Any]:
    model = one(db, 'forensic_models', identity)
    if model.get('benchmark_id'):
        raise HTTPException(
            409, 'Use the immutable locked research report; original labels do not apply to this model'
        )
    uri = get_settings().forensic_evaluation_mongo_uri
    if not uri:
        raise HTTPException(
            409, 'Protected evaluation identity is not configured; unlabeled diagnostics remain available'
        )
    if model['entity_type'] != 'transactions':
        raise HTTPException(
            422, 'Protected ground truth is transaction-grain; no labels are inferred for other grains'
        )
    artifact = service.load_artifact(model)
    # The evaluator connection has read access only to protected labels, never feature extraction.
    with MongoClient[dict[str, Any]](uri, serverSelectionTimeoutMS=5000) as client:
        evaluation_db = client[get_settings().mongo_db]
        labels = list(
            evaluation_db.ecosystem_anomaly_ground_truth.find({'dataset_id': model['dataset_id']}, {'_id': 0})
        )
    label_index = {row.get('transaction_id') or row.get('entity_id'): row for row in labels}
    report = {
        'id': service.digest([identity, 'protected-evaluation-v1']),
        'dataset_id': model['dataset_id'],
        'model_id': identity,
        'recorded_at': service.now(),
        'ground_truth_rows': len(labels),
        'notice': 'Synthetic scenario recall; not verified real-world fraud accuracy.',
        'splits': {},
    }
    for key, ids in artifact['split_snapshot_ids'].items():
        snapshots = {
            row['id']: row
            for row in db.forensic_features.find(
                {'dataset_id': model['dataset_id'], 'id': {'$in': ids}}, {'_id': 0, 'id': 1, 'entity_id': 1}
            )
        }
        truth = [int(snapshots[sid]['entity_id'] in label_index) for sid in ids]
        if key == 'train':
            report['splits'][key] = {
                'observations': len(ids),
                'positives': sum(truth),
                'prevalence': sum(truth) / len(truth),
            }
        else:
            categories = [
                str(label_index.get(snapshots[sid]['entity_id'], {}).get('scenario', 'unlabelled'))
                for sid in ids
            ]
            report['splits'][key] = evaluate(
                truth,
                np.asarray(artifact['scores'][key]),
                artifact['threshold'],
                model['configuration']['top_k'],
                categories,
            )
    audit(db, actor, 'forensics.protected_evaluation', identity)
    db.forensic_evaluations.update_one(
        {'dataset_id': model['dataset_id'], 'id': report['id']}, {'$setOnInsert': report}, upsert=True
    )
    return (
        db.forensic_evaluations.find_one({'dataset_id': model['dataset_id'], 'id': report['id']}, {'_id': 0})
        or report
    )


@router.get('/evaluations')
def evaluations(actor: Admin, db: DB) -> dict[str, Any]:
    return {
        'items': list(
            db.forensic_evaluations.find({'dataset_id': dataset(db)}, {'_id': 0})
            .sort('recorded_at', -1)
            .limit(100)
        )
    }


@router.get('/alerts')
def alerts(
    actor: Reader,
    db: DB,
    entity_type: str | None = None,
    contractor_id: str | None = None,
    agency_id: str | None = None,
    project_id: str | None = None,
    model_id: str | None = None,
    review_status: str | None = None,
    min_score: float = Query(0, ge=0, le=1),
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(25, ge=1, le=100),
    after: str = '',
) -> dict[str, Any]:
    query: dict[str, Any] = {'dataset_id': dataset(db), 'score': {'$gte': min_score}}
    for key, value in [
        ('entity_type', entity_type),
        ('model_id', model_id),
        ('review_status', review_status),
        ('context.contractor_id', contractor_id),
        ('context.agency_id', agency_id),
        ('context.project_id', project_id),
    ]:
        if value:
            query[key] = value
    if date_from or date_to:
        query['observation_date'] = {}
        if date_from:
            query['observation_date']['$gte'] = date_from.isoformat()
        if date_to:
            query['observation_date']['$lte'] = date_to.isoformat()
    full = dict(query)
    if after:
        query['id'] = {'$gt': after}
    rows = list(db.forensic_alerts.find(query, {'_id': 0}).sort('id', 1).limit(limit + 1))
    groups = list(
        db.forensic_alerts.aggregate(
            [
                {'$match': full},
                {'$group': {'_id': '$group_id', 'detections': {'$sum': 1}}},
                {'$sort': {'detections': -1}},
                {'$limit': 100},
            ]
        )
    )
    return {
        'items': rows[:limit],
        'total': db.forensic_alerts.count_documents(full),
        'groups': groups,
        'next_cursor': rows[limit - 1]['id'] if len(rows) > limit else None,
        'notice': service.NOTICE,
    }


@router.get('/alerts/{identity}')
def alert(identity: str, actor: Reader, db: DB) -> dict[str, Any]:
    row = one(db, 'forensic_alerts', identity)
    reviews = list(
        db.forensic_reviews.find({'dataset_id': row['dataset_id'], 'alert_id': identity}, {'_id': 0})
        .sort('revision', -1)
        .limit(100)
    )
    reviews.reverse()
    return row | {
        'reviews': reviews,
        'revision': reviews[-1]['revision'] if reviews else 0,
        'related_detections': list(
            db.forensic_alerts.find(
                {'dataset_id': row['dataset_id'], 'group_id': row['group_id']}, {'_id': 0}
            ).limit(100)
        ),
    }


@router.post('/alerts/{identity}/review')
def review(identity: str, body: AlertReview, actor: Writer, db: DB) -> dict[str, Any]:
    row = alert(identity, actor, db)
    if body.expected_revision != row['revision']:
        raise HTTPException(409, 'Review changed; refresh before submitting')
    previous = row['reviews'][-1] if row['reviews'] else {}
    assignee = body.assignee_id or previous.get('assignee_id') or actor.id
    if actor.role != Role.admin and assignee != actor.id:
        raise HTTPException(403, 'Only the assigned reviewer or administrator may record a decision')
    if not ObjectId.is_valid(assignee) or not db.users.find_one(
        {'_id': ObjectId(assignee), 'is_active': True, 'role': {'$in': ['admin', 'reviewer']}}
    ):
        raise HTTPException(422, 'Assignee must be an active authorized reviewer')
    decision = {
        'dataset_id': row['dataset_id'],
        'alert_id': identity,
        'revision': row['revision'] + 1,
        'status': body.status,
        'note': body.note,
        'assignee_id': assignee,
        'actor_id': actor.id,
        'recorded_at': service.now(),
    }
    audit(db, actor, 'forensics.review_requested', identity)
    try:
        db.forensic_reviews.insert_one(dict(decision))
    except DuplicateKeyError as error:
        raise HTTPException(409, 'Concurrent review; refresh before submitting') from error
    db.forensic_alerts.update_one(
        {
            'dataset_id': row['dataset_id'],
            'id': identity,
            '$or': [
                {'review_revision': {'$exists': False}},
                {'review_revision': {'$lt': decision['revision']}},
            ],
        },
        {'$set': {'review_status': body.status, 'review_revision': decision['revision']}},
    )
    return decision


@router.get('/graph/{contractor}')
def relationship_graph(
    contractor: str,
    actor: Reader,
    db: DB,
    as_of: date | None = None,
    limit: int = Query(50, ge=1, le=100),
) -> dict[str, Any]:
    cutoff = as_of or date.today()
    if cutoff > date.today():
        raise HTTPException(422, 'Graph cutoff cannot be in the future')
    return graph(db, dataset(db), contractor, cutoff.isoformat(), limit)


@router.get('/monitoring')
def monitoring(actor: Admin, db: DB) -> dict[str, Any]:
    scope = {'dataset_id': dataset(db)}
    return {
        'dataset_id': scope['dataset_id'],
        'feature_snapshots': db.forensic_features.count_documents(scope),
        'registered_models': db.forensic_models.count_documents(scope),
        'alerts': db.forensic_alerts.count_documents(scope),
        'review_revisions': db.forensic_reviews.count_documents(scope),
        'status_counts': list(
            db.forensic_jobs.aggregate(
                [{'$match': scope}, {'$group': {'_id': '$status', 'count': {'$sum': 1}}}]
            )
        ),
        'notice': 'Observed counts only; automated drift-triggered retraining is not enabled.',
    }
