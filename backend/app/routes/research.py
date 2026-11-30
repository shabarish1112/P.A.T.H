"""Administrator-only research diagnostics; no public label or holdout endpoint."""

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pymongo import MongoClient

from app.core.config import get_settings
from app.government.research_diagnostics import audit as diagnose
from app.government.workflows import audit
from app.ml.research_methods import capacity_metrics
from app.routes.forensics import DB, Admin, Reader
from app.routes.governance import dataset
from app.schemas.research import CapacityRequest, ExperimentRequest
from app.services import research_service as service

router = APIRouter(prefix='/v1/research', tags=['Restricted synthetic research diagnostics'])


@router.get('/status')
def status(actor: Admin, db: DB) -> dict[str, Any]:
    scope = {'dataset_id': dataset(db)}
    diagnostics = db.forensic_research_reports.find_one(
        scope | {'id': 'original-zero-recall-diagnostic-v1'}, {'_id': 0}
    )
    return {
        'dataset_id': scope['dataset_id'],
        'benchmarks': list(db.forensic_research_benchmarks.find(scope, {'_id': 0}).limit(25)),
        'diagnostics': diagnostics,
        'jobs': list(db.forensic_research_jobs.find(scope, {'_id': 0}).sort('created_at', -1).limit(10)),
        'notice': (
            'Protected research diagnostics. Original test set is diagnostic only; '
            'new holdout stays locked during validation.'
        ),
    }


@router.post('/diagnose')
def diagnose_original(actor: Admin, db: DB) -> dict[str, Any]:
    service.initialize(db)
    settings = get_settings()
    if not settings.forensic_evaluation_mongo_uri:
        raise HTTPException(409, 'Separate protected evaluator is required')
    original_path = Path(__file__).resolve().parents[3] / '.local/level4-benchmark-transactions-900.json'
    original = json.loads(original_path.read_text(encoding='utf-8'))
    if original['job']['dataset_id'] != dataset(db):
        raise HTTPException(409, 'Select the original benchmark operational dataset for this audit')
    with MongoClient[dict[str, Any]](settings.forensic_evaluation_mongo_uri) as client:
        report = diagnose(db, client[settings.mongo_db], original)
    audit(db, actor, 'research.protected_diagnostic', report['id'])
    if not db.forensic_research_reports.find_one({'dataset_id': report['dataset_id'], 'id': report['id']}):
        db.forensic_research_reports.insert_one(dict(report))
    return {'status': 'original diagnostic preserved', 'report_id': report['id']}


@router.post('/experiments', status_code=202)
def start(body: ExperimentRequest, tasks: BackgroundTasks, actor: Admin, db: DB) -> dict[str, Any]:
    if os.environ.get('VERCEL') == '1':
        raise HTTPException(
            409, 'Locked research experiments require a persistent worker; run them outside Vercel'
        )
    row = service.start(db, dataset(db), body, actor)
    tasks.add_task(service.execute, db, row['id'], actor)
    return row


@router.get('/experiments')
def experiments(actor: Admin, db: DB, benchmark_id: str = 'path-research-benchmark-v1') -> dict[str, Any]:
    service.benchmark(db, dataset(db), benchmark_id)
    scope = {'dataset_id': dataset(db), 'benchmark_id': benchmark_id}
    return {
        'items': list(db.forensic_experiments.find(scope, {'_id': 0, 'validation_scores': 0}).limit(100)),
        'report': db.forensic_research_reports.find_one(scope | {'status': 'evaluated_once'}, {'_id': 0}),
        'selection_scope': 'validation only; final report cannot change frozen candidate selection',
    }


@router.post('/capacity')
def capacity(body: CapacityRequest, actor: Admin, db: DB) -> dict[str, Any]:
    row = db.forensic_experiments.find_one({'dataset_id': dataset(db), 'id': body.candidate_id}, {'_id': 0})
    if not row:
        raise HTTPException(404, 'Candidate unavailable in this dataset')
    labels = service.protected_labels(row['benchmark_id'], ['validation'])
    ordered = sorted(labels, key=lambda item: item['entity_id'])
    return capacity_metrics(
        [item['label'] for item in ordered],
        np.asarray(row['validation_scores']),
        body.threshold,
        body.daily_capacity,
    ) | {'scope': 'validation only'}


@router.post('/jobs/{identity}/cancel')
def cancel(identity: str, actor: Admin, db: DB) -> dict[str, Any]:
    scope = {'dataset_id': dataset(db), 'id': identity, 'status': {'$in': ['queued', 'running']}}
    if db.forensic_research_jobs.update_one(scope, {'$set': {'cancel_requested': True}}).modified_count != 1:
        raise HTTPException(409, 'Research job is not active in this dataset')
    audit(db, actor, 'research.cancel_requested', identity)
    return {'status': 'cancellation requested at the next safe experiment boundary'}


@router.get('/records/{identity}')
def record(identity: str, actor: Reader, db: DB) -> dict[str, Any]:
    row = db.forensic_research_records.find_one({'dataset_id': dataset(db), 'id': identity}, {'_id': 0})
    if not row:
        raise HTTPException(404, 'Controlled research record unavailable in this dataset')
    return row
