"""Locked synthetic research: validation search precedes one immutable final evaluation."""

import hashlib
import json
import platform
import time
import uuid
from collections import Counter
from typing import Any

import numpy as np
import sklearn
from fastapi import HTTPException
from pymongo import MongoClient
from pymongo.database import Database

from app.core.config import get_settings
from app.government.research_benchmark import FEATURE_VERSION, FEATURES, GROUPS, extract
from app.government.research_diagnostics import feature_quality
from app.government.workflows import audit
from app.ml.forensic_evaluation import ensemble
from app.ml.forensic_models import fit_detector, normalize, score_detector
from app.ml.research_methods import capacity_metrics, promotion_gate, select_threshold, threshold_options
from app.schemas.auth import AuthUser
from app.schemas.forensics import ResearchRun
from app.schemas.research import ExperimentRequest
from app.services import forensic_service as model_store
from app.services.forensic_service import digest, now, save_artifact


def benchmark(db: Database[Any], dataset: str, identity: str) -> dict[str, Any]:
    row = db.forensic_research_benchmarks.find_one({'dataset_id': dataset, 'id': identity}, {'_id': 0})
    if not row:
        raise HTTPException(404, 'Research benchmark unavailable in this operational dataset scope')
    return row


def protected_labels(identity: str, splits: list[str]) -> list[dict[str, Any]]:
    settings = get_settings()
    if not settings.forensic_evaluation_mongo_uri:
        raise HTTPException(409, 'Separate protected evaluator is required')
    with MongoClient[dict[str, Any]](settings.forensic_evaluation_mongo_uri) as client:
        return list(
            client[settings.mongo_db].forensic_research_labels.find(
                {'benchmark_id': identity, 'split': {'$in': splits}}, {'_id': 0}
            )
        )


def initialize(db: Database[Any]) -> None:
    for name in ('forensic_research_reports', 'forensic_experiments', 'forensic_research_jobs'):
        db[name].create_index([('dataset_id', 1), ('id', 1)], unique=True)
    db.forensic_promotions.create_index([('dataset_id', 1), ('model_id', 1)], unique=True)


def start(db: Database[Any], dataset: str, body: ExperimentRequest, actor: AuthUser) -> dict[str, Any]:
    initialize(db)
    manifest = benchmark(db, dataset, body.benchmark_id)
    if db.forensic_research_reports.find_one(
        {'dataset_id': dataset, 'benchmark_id': body.benchmark_id, 'status': 'evaluated_once'}
    ):
        raise HTTPException(409, 'Final research report already exists; this holdout cannot be tuned again')
    if manifest.get('selection_frozen') and (
        manifest.get('status') == 'evaluated_once'
        or manifest.get('request_checksum') != digest(body.model_dump())
    ):
        raise HTTPException(
            409,
            'This holdout is locked/consumed. Preserve it; '
            'a new research version is required for new tuning.',
        )
    identity = uuid.uuid4().hex
    claimed = db.forensic_research_benchmarks.update_one(
        {'id': body.benchmark_id, 'dataset_id': dataset, 'running_job': {'$exists': False}},
        {'$set': {'running_job': identity, 'request_checksum': digest(body.model_dump())}},
    )
    if claimed.modified_count != 1:
        raise HTTPException(409, 'Benchmark already has an active research job')
    row = {
        'id': identity,
        'dataset_id': dataset,
        'benchmark_id': body.benchmark_id,
        'request': body.model_dump(),
        'status': 'queued',
        'stage': 'queued',
        'created_at': now(),
        'processed': 0,
        'cancel_requested': False,
    }
    audit(db, actor, 'research.experiment_requested', identity)
    db.forensic_research_jobs.insert_one(dict(row))
    return row


def make_matrix(rows: list[dict[str, Any]], names: list[str]) -> np.ndarray:
    return np.asarray(
        [
            [np.nan if row['values'].get(name) is None else row['values'][name] for name in names]
            for row in rows
        ],
        dtype=float,
    )


def rules(rows: list[dict[str, Any]]) -> np.ndarray:
    return np.asarray(
        [
            float(
                any(
                    [
                        abs(row['values']['invoice_net_error']) > 1e-9,
                        abs(row['values']['allocation_error']) > 1e-9,
                        (row['values']['invoice_ratio'] or 0) > 1,
                        row['values']['unlinked_reversal'] == 1,
                        row['values']['prior_reference_seen'] == 1,
                        row['values']['outside_approved_hours'] == 1,
                        row['values']['certified_ratio'] > 1,
                    ]
                )
            )
            for row in rows
        ]
    )


def grouped_recall_interval(
    rows: list[dict[str, Any]], labels: list[int], scores: np.ndarray, threshold: float
) -> list[float] | None:
    totals: dict[str, list[int]] = {}
    for index, row in enumerate(rows):
        group = totals.setdefault(row['group_id'], [0, 0])
        group[0] += labels[index]
        group[1] += int(labels[index] == 1 and scores[index] > threshold)
    groups = np.asarray(list(totals.values()))
    if groups[:, 0].sum() == 0:
        return None
    rng = np.random.default_rng(20261129)
    samples = []
    for _ in range(200):
        chosen = groups[rng.integers(0, len(groups), len(groups))].sum(axis=0)
        if chosen[0]:
            samples.append(chosen[1] / chosen[0])
    return np.quantile(samples, [0.025, 0.975]).tolist()


def execute(db: Database[Any], job_id: str, actor: AuthUser) -> None:
    job = db.forensic_research_jobs.find_one({'id': job_id}, {'_id': 0})
    if not job:
        return
    body = ExperimentRequest.model_validate(job['request'])
    dataset, identity = job['dataset_id'], body.benchmark_id
    scope = {'id': job_id, 'dataset_id': dataset}

    def stage(name: str, **extra: Any) -> None:
        latest = db.forensic_research_jobs.find_one(scope)
        if latest and latest.get('cancel_requested'):
            raise InterruptedError('Cancelled at a safe experiment boundary')
        db.forensic_research_jobs.update_one(scope, {'$set': {'stage': name, 'updated_at': now(), **extra}})

    try:
        manifest = benchmark(db, dataset, identity)
        stage('verifying sealed records and generating historical features', status='running')
        records = list(db.forensic_research_records.find({'benchmark_id': identity}, {'_id': 0}))
        # Preserve canonical insertion order for the builder's checksum.
        records.sort(key=lambda row: row['id'])
        if digest(records) != manifest['records_checksum']:
            raise ValueError('Sealed research records changed')
        rows = extract(records)
        parts = {
            key: sorted([row for row in rows if row['partition'] == key], key=lambda row: row['entity_id'])
            for key in ('train', 'validation', 'test')
        }
        group_sets = [{row['group_id'] for row in part} for part in parts.values()]
        if any(group_sets[a] & group_sets[b] for a in range(3) for b in range(a + 1, 3)):
            raise ValueError('Related scenario groups cross historical partitions')
        existing_ids = {
            row['id']
            for row in db.forensic_features.find(
                {'dataset_id': dataset, 'benchmark_id': identity, 'feature_version': FEATURE_VERSION},
                {'id': 1},
            )
        }
        missing = [row for row in rows if row['id'] not in existing_ids]
        for offset in range(0, len(missing), 500):
            stage('persisting historical feature batch', processed=len(existing_ids) + offset)
            db.forensic_features.insert_many([dict(row) for row in missing[offset : offset + 500]])
        stage('loading training/validation labels only', processed=len(rows))
        labels = protected_labels(identity, ['train', 'validation'])
        label_map = {row['entity_id']: row for row in labels}
        val_truth = [label_map[row['entity_id']]['label'] for row in parts['validation']]
        candidates = []
        states: dict[str, dict[str, Any]] = {}
        configs = [
            ('if', 100, 128, 1.0),
            ('if', 200, 256, 0.75),
            ('eif', 32, 128, 1.0),
            ('eif', 64, 256, 1.0),
            ('dif', 32, 128, 1.0),
            ('dif', 64, 256, 1.0),
            ('statistical', 32, 128, 1.0),
        ]
        tasks = [
            (algorithm, trees, sample, fraction, seed, 'combined')
            for algorithm, trees, sample, fraction in configs
            for seed in body.seeds
        ]
        tasks += [('if', 100, 128, 1.0, body.seeds[0], group) for group in GROUPS if group != 'combined']
        for index, (algorithm, trees, sample, fraction, seed, group) in enumerate(tasks):
            stage(f'validation experiment {index + 1}/{len(tasks)}: {algorithm}/{group}')
            names = GROUPS[group]
            config = ResearchRun(n_estimators=trees, max_samples=sample, max_features=fraction, seed=seed)
            if algorithm == 'dif' and trees == 64:
                config = config.model_copy(
                    update={'representations': 6, 'representation_dim': 20, 'hidden_dim': 64}
                )
            candidate_id = digest(
                [
                    identity,
                    manifest['configuration_checksum'],
                    algorithm,
                    config.model_dump(mode='json'),
                    group,
                    body.objective,
                    body.review_capacity,
                ]
            )
            existing = db.forensic_experiments.find_one(
                {'dataset_id': dataset, 'id': candidate_id}, {'_id': 0}
            )
            if existing:
                path = model_store.ARTIFACTS / (candidate_id[:32] + '.json')
                payload = path.read_bytes()
                if hashlib.sha256(payload).hexdigest() != existing['artifact_checksum']:
                    raise ValueError('Resumed experiment artifact failed integrity verification')
                saved = json.loads(payload)
                candidates.append(existing)
                states[candidate_id] = {
                    'state': saved['detector'],
                    'reference': saved['validation_reference'],
                }
                continue
            timer = time.perf_counter()
            state = fit_detector(make_matrix(parts['train'], names), algorithm, config)
            trained = time.perf_counter() - timer
            timer = time.perf_counter()
            raw = score_detector(make_matrix(parts['validation'], names), state)
            scoring = time.perf_counter() - timer
            reference = np.sort(raw).tolist()
            scores = normalize(raw, reference)
            threshold = select_threshold(val_truth, scores, body.objective, body.review_capacity)
            candidate = {
                'id': candidate_id,
                'dataset_id': dataset,
                'benchmark_id': identity,
                'algorithm': algorithm,
                'feature_group': group,
                'feature_names': names,
                'feature_version': FEATURE_VERSION,
                'seed': seed,
                'configuration': config.model_dump(mode='json'),
                'status': 'validation_evaluated',
                'training_count': len(parts['train']),
                'validation_count': len(parts['validation']),
                'training_seconds': trained,
                'validation_seconds': scoring,
                'validation': threshold,
                'validation_scores': scores.tolist(),
                'threshold_options': threshold_options(val_truth, scores, body.review_capacity),
                'registered_at': now(),
                'created_by': actor.id,
                'feature_schema_checksum': digest(names),
                'environment': {
                    'python': platform.python_version(),
                    'numpy': np.__version__,
                    'sklearn': sklearn.__version__,
                    'device': 'cpu',
                },
                'periods': {
                    key: {
                        'from': min(row['observation_date'] for row in part),
                        'through': max(row['observation_date'] for row in part),
                    }
                    for key, part in parts.items()
                },
                'split_fingerprint': digest(
                    {key: [row['id'] for row in part] for key, part in parts.items()}
                ),
            }
            file_id = candidate_id[:32]
            checksum, size = save_artifact(
                file_id,
                {
                    'detector': state,
                    'feature_version': FEATURE_VERSION,
                    'feature_names': names,
                    'validation_reference': reference,
                },
            )
            candidate.update(artifact_id=file_id, artifact_checksum=checksum, artifact_bytes=size)
            db.forensic_experiments.insert_one(dict(candidate))
            candidates.append(candidate)
            states[candidate_id] = {'state': state, 'reference': reference}

        def ordering(row: dict[str, Any]) -> tuple[float, float, float]:
            return (
                row['validation']['f1'],
                row['validation']['average_precision'] or 0,
                -row['training_seconds'],
            )

        primary = max(candidates, key=ordering)
        selected = [
            max(
                [
                    row
                    for row in candidates
                    if row['algorithm'] == algorithm
                    and row['seed'] == seed
                    and row['feature_group'] == 'combined'
                ],
                key=ordering,
            )
            for algorithm in ('if', 'eif', 'dif', 'statistical')
            for seed in body.seeds
        ]
        if primary['id'] not in {row['id'] for row in selected}:
            selected.append(primary)
        frozen = {
            'primary_candidate_id': primary['id'],
            'candidate_ids': [row['id'] for row in selected],
            'thresholds': {row['id']: row['validation']['threshold'] for row in selected},
            'frozen_at': now(),
            'selection_scope': 'validation only',
            'holdout_ids_checksum': manifest['locked_holdout']['ids_checksum'],
        }
        if manifest.get('selection_frozen'):
            previous = manifest['selection_frozen']
            if (
                previous['candidate_ids'] != frozen['candidate_ids']
                or previous['thresholds'] != frozen['thresholds']
            ):
                raise ValueError('Resume cannot change a frozen holdout selection')
            frozen = previous
        db.forensic_research_benchmarks.update_one(
            {'dataset_id': dataset, 'id': identity},
            {'$set': {'selection_frozen': frozen, 'status': 'holdout_locked'}},
        )
        stage('selection frozen; opening final protected holdout once')
        test_labels = protected_labels(identity, ['test'])
        if (
            digest(sorted(labels + test_labels, key=lambda row: row['entity_id']))
            != manifest['label_checksum']
        ):
            raise ValueError('Protected construction labels changed after benchmark sealing')
        test_map = {row['entity_id']: row for row in test_labels}
        truth = [test_map[row['entity_id']]['label'] for row in parts['test']]
        if (
            digest(sorted(row['entity_id'] for row in parts['test']))
            != manifest['locked_holdout']['ids_checksum']
        ):
            raise ValueError('Holdout membership changed')
        final = []
        normalized_sets = []
        for candidate in selected:
            state = states[candidate['id']]
            timer = time.perf_counter()
            raw = score_detector(make_matrix(parts['test'], candidate['feature_names']), state['state'])
            scores = normalize(raw, state['reference'])
            metrics = capacity_metrics(
                truth, scores, candidate['validation']['threshold'], body.review_capacity
            )
            inference_seconds = time.perf_counter() - timer
            metrics['group_bootstrap_recall_interval'] = grouped_recall_interval(
                parts['test'], truth, scores, metrics['threshold']
            )
            positive_groups = {row['group_id'] for row in test_labels if row['label'] == 1}
            categories = Counter(row['category'] for row in test_labels if row['label'] == 1)
            gate = promotion_gate(metrics, len(categories), len(positive_groups))
            detections = scores > metrics['threshold']
            category_results = {
                category: {
                    'positives': sum(
                        row['label'] == 1 and row['category'] == category for row in test_labels
                    ),
                    'detected': sum(
                        bool(detections[i])
                        and test_map[row['entity_id']]['label'] == 1
                        and test_map[row['entity_id']]['category'] == category
                        for i, row in enumerate(parts['test'])
                    ),
                }
                for category in categories
            }
            failures: dict[str, list[dict[str, Any]]] = {'false_negative': [], 'false_positive': []}
            for index, row in enumerate(parts['test']):
                kind = (
                    'false_negative'
                    if truth[index] and not detections[index]
                    else 'false_positive'
                    if not truth[index] and detections[index]
                    else None
                )
                if kind and len(failures[kind]) < 25:
                    failures[kind].append(
                        {
                            'entity_id': row['entity_id'],
                            'category': test_map[row['entity_id']]['category'],
                            'score': float(scores[index]),
                            'values': row['values'],
                            'context': row['context'],
                            'group_id': row['group_id'],
                        }
                    )
            final.append(
                {
                    'candidate_id': candidate['id'],
                    'algorithm': candidate['algorithm'],
                    'seed': candidate['seed'],
                    'feature_group': candidate['feature_group'],
                    'metrics': metrics,
                    'promotion_gate': gate,
                    'inference_seconds': inference_seconds,
                    'category_results': category_results,
                    'failures': failures,
                    'scores': scores.tolist(),
                }
            )
            normalized_sets.append(scores)
        # Equal weights are fixed before final labels; hybrid rules remain distinct from ML detections.
        val_rule = rules(parts['validation'])
        test_rule = rules(parts['test'])
        ensemble_val = ensemble([np.asarray(row['validation_scores']) for row in selected])
        ensemble_threshold = select_threshold(val_truth, ensemble_val, body.objective, body.review_capacity)
        ensemble_test = ensemble(normalized_sets)
        rule_report = capacity_metrics(truth, test_rule, 0.5, body.review_capacity)
        ensemble_report = capacity_metrics(
            truth, ensemble_test, ensemble_threshold['threshold'], body.review_capacity
        )
        hybrid_report = capacity_metrics(
            truth, np.maximum(test_rule, ensemble_test), ensemble_threshold['threshold'], body.review_capacity
        )
        report = {
            'id': digest([identity, 'locked-final-v1']),
            'dataset_id': dataset,
            'benchmark_id': identity,
            'recorded_at': now(),
            'selection': frozen,
            'status': 'evaluated_once',
            'population': {
                key: {
                    'observations': len(part),
                    'positive': sum(
                        (label_map if key != 'test' else test_map)[row['entity_id']]['label'] for row in part
                    ),
                    'groups': len({row['group_id'] for row in part}),
                }
                for key, part in parts.items()
            },
            'feature_quality': {key: feature_quality(part, list(FEATURES)) for key, part in parts.items()},
            'final_models': final,
            'deterministic_rules': rule_report,
            'equal_weight_ensemble': ensemble_report,
            'hybrid_rules_plus_ml': hybrid_report,
            'validation_rule_metrics': capacity_metrics(val_truth, val_rule, 0.5, body.review_capacity),
            'primary_result': next(row for row in final if row['candidate_id'] == primary['id']),
            'generalization': {
                'status': 'not established',
                'notice': (
                    'Distinct chronological scenario groups; '
                    'no unseen-template/geography/seed-generation holdout claim'
                ),
            },
            'notice': (
                'Controlled synthetic benchmark; original national zero-recall evaluation preserved. '
                'Not real-world fraud validation.'
            ),
        }
        if report['primary_result']['promotion_gate']['passed']:
            model_id = uuid.uuid4().hex
            chosen = states[primary['id']]
            raw_scores = {
                key: score_detector(make_matrix(parts[key], primary['feature_names']), chosen['state'])
                for key in ('validation', 'test')
            }
            artifact = {
                'feature_version': FEATURE_VERSION,
                'feature_names': primary['feature_names'],
                'detector': chosen['state'],
                'validation_reference': chosen['reference'],
                'split_snapshot_ids': {key: [row['id'] for row in part] for key, part in parts.items()},
                'raw_scores': {key: value.tolist() for key, value in raw_scores.items()},
                'scores': {
                    key: normalize(value, chosen['reference']).tolist() for key, value in raw_scores.items()
                },
                'threshold': primary['validation']['threshold'],
            }
            checksum, size = save_artifact(model_id, artifact)
            record = {
                'id': model_id,
                'dataset_id': dataset,
                'benchmark_id': identity,
                'algorithm': primary['algorithm'],
                'entity_type': 'transactions',
                'feature_version': FEATURE_VERSION,
                'feature_names': primary['feature_names'],
                'status': 'research_evaluated',
                'registered_at': now(),
                'registered_by': actor.id,
                'configuration': primary['configuration'] | {'max_rows': len(rows)},
                'split_counts': {key: len(part) for key, part in parts.items()},
                'training_seconds': primary['training_seconds'],
                'inference_seconds': report['primary_result']['inference_seconds'],
                'artifact_checksum': checksum,
                'artifact_bytes': size,
                'threshold': primary['validation']['threshold'],
                'notice': 'Qualified controlled synthetic benchmark only; not real-world fraud validation',
            }
            db.forensic_models.insert_one(dict(record))
            db.forensic_promotions.insert_one(
                {
                    'dataset_id': dataset,
                    'model_id': model_id,
                    'benchmark_id': identity,
                    'passed': True,
                    'artifact_checksum': checksum,
                    'threshold': record['threshold'],
                    'gate': report['primary_result']['promotion_gate'],
                    'recorded_at': now(),
                }
            )
            report['registered_model_id'] = model_id
        for algorithm in ('if', 'eif', 'dif', 'statistical'):
            values = [row['metrics']['f1'] for row in final if row['algorithm'] == algorithm]
            report.setdefault('seed_uncertainty', {})[algorithm] = {
                'f1_mean': float(np.mean(values)),
                'f1_std': float(np.std(values)),
                'f1_range': [min(values), max(values)],
            }
        db.forensic_research_reports.insert_one(dict(report))
        db.forensic_research_benchmarks.update_one(
            {'id': identity, 'dataset_id': dataset},
            {'$set': {'status': 'evaluated_once', 'report_id': report['id']}},
        )
        stage('completed; holdout permanently consumed', status='completed', report_id=report['id'])
        audit(db, actor, 'research.locked_evaluation_completed', identity)
    except InterruptedError:
        db.forensic_research_jobs.update_one(
            scope, {'$set': {'status': 'cancelled', 'stage': 'cancelled; any frozen holdout stays locked'}}
        )
    except Exception:
        import logging

        logging.getLogger(__name__).exception('research_experiment_failed', extra={'job_id': job_id})
        db.forensic_research_jobs.update_one(
            scope,
            {'$set': {'status': 'failed', 'stage': 'failed; prior results and any frozen holdout preserved'}},
        )
    finally:
        db.forensic_research_benchmarks.update_one(
            {'id': identity, 'dataset_id': dataset}, {'$unset': {'running_job': ''}}
        )
