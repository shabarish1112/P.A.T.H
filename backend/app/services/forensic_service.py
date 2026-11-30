"""Persisted research jobs, immutable JSON models, correlated alerts and review history."""

import hashlib
import json
import platform
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import sklearn
from fastapi import HTTPException
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.government.forensic_features import SCHEMAS, VERSION, generate, partition
from app.government.workflows import audit
from app.ml.forensic_evaluation import ensemble, evaluate
from app.ml.forensic_models import fit_detector, normalize, score_detector, transform
from app.schemas.auth import AuthUser
from app.schemas.forensics import ResearchRun

ARTIFACTS = Path(__file__).resolve().parents[3] / '.local' / 'forensic-artifacts'
NOTICE = 'Synthetic research observation requiring human review; not a probability or finding of fraud.'


def now() -> str:
    return datetime.now(UTC).isoformat()


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def distribution_shift(first: np.ndarray, second: np.ndarray) -> float:
    points = np.sort(np.concatenate([first, second]))
    difference = np.searchsorted(np.sort(first), points, side='right') / len(first) - np.searchsorted(
        np.sort(second), points, side='right'
    ) / len(second)
    return float(np.max(np.abs(difference)))


def initialize(db: Database[Any]) -> None:
    for name in ('forensic_jobs', 'forensic_models', 'forensic_alerts', 'forensic_evaluations'):
        db[name].create_index([('dataset_id', 1), ('id', 1)], unique=True)
    for name, field in [
        ('forensic_reviews', 'alert_id'),
        ('forensic_activations', 'entity_type'),
        ('forensic_thresholds', 'model_id'),
    ]:
        db[name].create_index([('dataset_id', 1), (field, 1), ('revision', 1)], unique=True)
    db.forensic_alerts.create_index([('dataset_id', 1), ('entity_type', 1), ('score', -1), ('id', 1)])
    db.forensic_features.create_index(
        [('dataset_id', 1), ('feature_version', 1), ('entity_type', 1), ('observation_date', 1)]
    )


def create_job(db: Database[Any], dataset: str, config: ResearchRun, actor: AuthUser) -> dict[str, Any]:
    initialize(db)
    key = 'forensic:' + dataset
    active = db.locks.find_one({'_id': key})
    if active and active['expires_at'] > now():
        raise HTTPException(409, 'A forensic job is already running for this dataset')
    identity = uuid.uuid4().hex
    expires = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    try:
        if active:
            acquired = db.locks.update_one(
                {'_id': key, 'expires_at': active['expires_at']},
                {'$set': {'job_id': identity, 'expires_at': expires}},
            )
            if acquired.modified_count != 1:
                raise HTTPException(409, 'A concurrent forensic job acquired the lease')
        else:
            db.locks.insert_one({'_id': key, 'job_id': identity, 'expires_at': expires})
    except DuplicateKeyError as error:
        raise HTTPException(409, 'A forensic job is already running') from error
    row = {
        'id': identity,
        'dataset_id': dataset,
        'config': config.model_dump(mode='json'),
        'status': 'queued',
        'stage': 'queued',
        'created_at': now(),
        'actor_id': actor.id,
        'cancel_requested': False,
        'processed': 0,
        'model_ids': [],
        'notice': NOTICE,
    }
    audit(db, actor, 'forensics.training_requested', identity)
    db.forensic_jobs.insert_one(dict(row))
    return row


def load_artifact(row: dict[str, Any]) -> dict[str, Any]:
    identity = row['id']
    if len(identity) != 32 or any(char not in '0123456789abcdef' for char in identity):
        raise HTTPException(409, 'Invalid artifact identity')
    path = ARTIFACTS / (identity + '.json')
    try:
        if path.is_symlink() or path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError('Artifact exceeds safe size')
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != row['artifact_checksum']:
            raise ValueError('Artifact integrity mismatch')
        artifact = json.loads(payload)
        from app.government.research_benchmark import FEATURE_VERSION as RESEARCH_VERSION
        from app.government.research_benchmark import GROUPS

        allowed = (
            artifact['feature_version'] == VERSION
            and artifact['feature_names'] == list(SCHEMAS[row['entity_type']])
        ) or (
            artifact['feature_version'] == RESEARCH_VERSION
            and artifact['feature_names'] == row.get('feature_names')
            and artifact['feature_names'] in list(GROUPS.values())
        )
        if not allowed or artifact['feature_version'] != row['feature_version']:
            raise ValueError('Artifact schema mismatch')
        return artifact
    except (OSError, ValueError, KeyError) as error:
        raise HTTPException(409, 'Model artifact unavailable or failed integrity verification') from error


def save_artifact(identity: str, artifact: dict[str, Any]) -> tuple[str, int]:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(artifact, allow_nan=False, separators=(',', ':')).encode()
    if len(payload) > 64 * 1024 * 1024:
        raise ValueError('Artifact exceeds 64 MiB resource limit')
    temporary = ARTIFACTS / (identity + '.tmp')
    temporary.write_bytes(payload)
    temporary.replace(ARTIFACTS / (identity + '.json'))
    return hashlib.sha256(payload).hexdigest(), len(payload)


def matrix(rows: list[dict[str, Any]], grain: str, names: list[str] | None = None) -> np.ndarray:
    from app.government.research_benchmark import FEATURE_VERSION as RESEARCH_VERSION
    from app.government.research_benchmark import GROUPS

    version = rows[0]['feature_version'] if rows else VERSION
    expected = names or list(SCHEMAS[grain])
    allowed = (
        version == VERSION
        and expected == list(SCHEMAS[grain])
        or version == RESEARCH_VERSION
        and expected in list(GROUPS.values())
    )
    if not allowed or any(row['feature_version'] != version or row['entity_type'] != grain for row in rows):
        raise ValueError('Feature schema or analytical grain mismatch')
    if len({row['dataset_id'] for row in rows}) != 1:
        raise ValueError('Features cannot mix datasets')
    return np.asarray(
        [
            [np.nan if row['values'][name] is None else row['values'][name] for name in expected]
            for row in rows
        ],
        dtype=float,
    )


def execute(db: Database[Any], job_id: str, actor: AuthUser) -> None:
    job = db.forensic_jobs.find_one({'id': job_id})
    if not job:
        return
    dataset = job['dataset_id']
    config = ResearchRun.model_validate(job['config'])
    models = []

    def stage(name: str, **values: Any) -> None:
        db.forensic_jobs.update_one(
            {'id': job_id, 'dataset_id': dataset}, {'$set': {'stage': name, 'updated_at': now(), **values}}
        )

    def check() -> None:
        latest = db.forensic_jobs.find_one({'id': job_id, 'dataset_id': dataset})
        if latest and latest.get('cancel_requested'):
            raise InterruptedError('Cancelled between safe execution stages')
        if (datetime.now(UTC) - datetime.fromisoformat(job['created_at'])).total_seconds() > 7000:
            raise InterruptedError('Resource time limit reached')

    try:
        stage('generating historical features', status='running')
        rows = generate(db, dataset, config, check)
        stage('validating chronological partitions', processed=len(rows))
        parts = {
            key: [row for row in rows if partition(row['observation_date'], config) == key]
            for key in ('train', 'validation', 'test')
        }
        if any(len(part) < 5 for part in parts.values()):
            raise ValueError('At least five observations are required in each chronological split')
        if any(row['known_as_of'] > row['observation_date'] for row in rows):
            raise ValueError('Future knowledge in feature snapshot')
        data = {key: matrix(part, config.entity_type) for key, part in parts.items()}
        score_sets: dict[str, list[np.ndarray]] = {'validation': [], 'test': []}
        for algorithm in config.algorithms:
            check()
            stage('training ' + algorithm)
            timer = time.perf_counter()
            detector = fit_detector(data['train'], algorithm, config)
            training_seconds = time.perf_counter() - timer
            check()
            timer = time.perf_counter()
            raw = {key: score_detector(data[key], detector) for key in ('validation', 'test')}
            inference_seconds = time.perf_counter() - timer
            if any(not np.isfinite(values).all() for values in raw.values()):
                raise ValueError('Nonfinite model scores')
            reference = np.sort(raw['validation']).tolist()
            normalized = {key: normalize(values, reference) for key, values in raw.items()}
            threshold = config.threshold_percentile / 100
            evaluation = {
                key: evaluate(None, values, threshold, config.top_k) for key, values in normalized.items()
            }
            identity = uuid.uuid4().hex
            artifact = {
                'feature_version': VERSION,
                'feature_names': list(SCHEMAS[config.entity_type]),
                'detector': detector,
                'validation_reference': reference,
                'split_snapshot_ids': {key: [row['id'] for row in part] for key, part in parts.items()},
                'scores': {key: values.tolist() for key, values in normalized.items()},
                'raw_scores': {key: values.tolist() for key, values in raw.items()},
                'threshold': threshold,
            }
            checksum, size = save_artifact(identity, artifact)
            record = {
                'id': identity,
                'dataset_id': dataset,
                'dataset_version': dataset,
                'job_id': job_id,
                'algorithm': algorithm,
                'entity_type': config.entity_type,
                'feature_version': VERSION,
                'feature_names': artifact['feature_names'],
                'configuration': job['config'],
                'split_counts': {key: len(part) for key, part in parts.items()},
                'split_fingerprint': digest(artifact['split_snapshot_ids']),
                'threshold': threshold,
                'training_seconds': training_seconds,
                'inference_seconds': inference_seconds,
                'artifact_checksum': checksum,
                'artifact_bytes': size,
                'format': 'validated JSON only',
                'environment': {
                    'python': platform.python_version(),
                    'numpy': np.__version__,
                    'sklearn': sklearn.__version__,
                    'device': 'cpu',
                },
                'registered_at': now(),
                'registered_by': actor.id,
                'status': 'research_evaluated',
                'evaluation': evaluation,
                'feature_quality': detector['preprocessor'],
                'score_drift': {
                    'ks_statistic': distribution_shift(raw['validation'], raw['test']),
                    'basis': 'Validation versus held-out raw score distributions; not a retraining trigger',
                },
                'notice': NOTICE,
            }
            db.forensic_models.insert_one(dict(record))
            models.append(identity)
            for key in score_sets:
                score_sets[key].append(normalized[key])
            stage('registered ' + algorithm, model_ids=models)
        if len(models) > 1:
            summary = {
                key: evaluate(None, ensemble(values), config.threshold_percentile / 100, config.top_k)
                for key, values in score_sets.items()
            }
            stage(
                'comparison complete',
                ensemble=summary,
                disagreement={
                    'test_mean_score_range': float(np.mean(np.ptp(np.stack(score_sets['test']), axis=0)))
                },
            )
        stage('completed', status='completed', model_ids=models, completed_at=now())
        audit(db, actor, 'forensics.training_completed', job_id)
    except InterruptedError:
        stage('cancelled at safe checkpoint', status='cancelled', model_ids=models)
    except Exception:
        import logging

        logging.getLogger(__name__).exception('forensic_job_failed', extra={'job_id': job_id})
        stage(
            'failed; check protected server diagnostics and input coverage', status='failed', model_ids=models
        )
    finally:
        db.locks.delete_one({'_id': 'forensic:' + dataset, 'job_id': job_id})


def infer(
    db: Database[Any], model: dict[str, Any], actor: AuthUser, job_id: str | None = None
) -> dict[str, Any]:
    artifact = load_artifact(model)
    threshold_row = db.forensic_thresholds.find_one(
        {'dataset_id': model['dataset_id'], 'model_id': model['id']}, {'_id': 0}, sort=[('revision', -1)]
    )
    threshold = threshold_row['threshold'] if threshold_row else model['threshold']
    ids = artifact['split_snapshot_ids']['test']
    created, total = 0, 0
    for start in range(0, len(ids), 500):
        if job_id:
            job = db.forensic_jobs.find_one({'dataset_id': model['dataset_id'], 'id': job_id})
            if job and job.get('cancel_requested'):
                raise InterruptedError('Inference cancelled at a batch boundary')
            db.forensic_jobs.update_one(
                {'id': job_id}, {'$set': {'processed': total, 'stage': 'scoring held-out batch'}}
            )
        rows = list(
            db.forensic_features.find(
                {'dataset_id': model['dataset_id'], 'id': {'$in': ids[start : start + 500]}}, {'_id': 0}
            )
        )
        if len(rows) != len(ids[start : start + 500]):
            raise HTTPException(409, 'Required feature snapshots are unavailable')
        values = matrix(rows, model['entity_type'], model['feature_names'])
        raw = score_detector(values, artifact['detector'])
        normalized = normalize(raw, artifact['validation_reference'])
        scaled = transform(values, artifact['detector']['preprocessor'])
        for index, row in enumerate(rows):
            total += 1
            if normalized[index] <= threshold:
                continue
            identity = digest([model['id'], row['id'], threshold_row['revision'] if threshold_row else 0])
            context = row['context']
            group_source = context.get('invoice_id') or context.get('contract_id') or row['entity_id']
            group = digest([model['dataset_id'], group_source, row['observation_date'][:7]])
            kept = artifact['detector']['preprocessor']['keep']
            deviations = sorted(range(len(kept)), key=lambda col: abs(scaled[index, col]), reverse=True)[:3]
            observations = [
                {
                    'feature': model['feature_names'][kept[col]],
                    'observed': row['values'][model['feature_names'][kept[col]]],
                    'training_median': artifact['detector']['preprocessor']['median'][col],
                    'robust_deviation': float(scaled[index, col]),
                }
                for col in deviations
                if row['values'][model['feature_names'][kept[col]]] is not None
            ]
            alert = {
                'id': identity,
                'dataset_id': model['dataset_id'],
                'entity_type': model['entity_type'],
                'entity_id': row['entity_id'],
                'observation_date': row['observation_date'],
                'detected_at': now(),
                'model_id': model['id'],
                'algorithm': model['algorithm'],
                'feature_version': model['feature_version'],
                'snapshot_id': row['id'],
                'raw_score': float(raw[index]),
                'score': float(normalized[index]),
                'threshold': threshold,
                'threshold_revision': threshold_row['revision'] if threshold_row else 0,
                'priority': 'high' if normalized[index] >= 0.99 else 'review',
                'group_id': group,
                'observations': observations,
                'source_lineage': row['source_lineage'],
                'context': context,
                'missing_features': row['missing_features'],
                'review_status': 'pending',
                'explanation_method': (
                    'Contextual deviations from training medians; not causal model attribution'
                ),
                'notice': NOTICE,
            }
            result = db.forensic_alerts.update_one(
                {'dataset_id': model['dataset_id'], 'id': identity}, {'$setOnInsert': alert}, upsert=True
            )
            created += int(result.upserted_id is not None)
    audit(db, actor, 'forensics.inference_completed', model['id'])
    return {
        'processed': total,
        'new_alerts': created,
        'model_id': model['id'],
        'scope': 'registered held-out test snapshots',
        'notice': NOTICE,
    }


def execute_inference(db: Database[Any], job_id: str, model: dict[str, Any], actor: AuthUser) -> None:
    scope = {'dataset_id': model['dataset_id'], 'id': job_id}
    db.forensic_jobs.update_one(scope, {'$set': {'status': 'running', 'stage': 'loading verified artifact'}})
    try:
        result = infer(db, model, actor, job_id)
        db.forensic_jobs.update_one(
            scope,
            {
                '$set': {
                    'status': 'completed',
                    'stage': 'inference completed',
                    'processed': result['processed'],
                    'result': result,
                    'completed_at': now(),
                }
            },
        )
    except InterruptedError:
        db.forensic_jobs.update_one(
            scope, {'$set': {'status': 'cancelled', 'stage': 'cancelled at batch boundary'}}
        )
    except Exception:
        import logging

        logging.getLogger(__name__).exception('forensic_inference_failed', extra={'job_id': job_id})
        db.forensic_jobs.update_one(
            scope, {'$set': {'status': 'failed', 'stage': 'inference failed; active model unchanged'}}
        )
    finally:
        db.locks.delete_one({'_id': 'forensic:' + model['dataset_id'], 'job_id': job_id})
