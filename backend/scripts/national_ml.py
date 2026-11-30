"""Bounded full-population research fitting/scoring; no efficacy or promotion claim."""

import json
import math
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import numpy as np
from pymongo import MongoClient

from app.government.investigations import checksum, now
from app.ml.forensic_models import fit_detector, normalize, score_detector
from app.schemas.forensics import ResearchRun
from app.services.forensic_service import save_artifact
from app.services.national_detection import ROOT

NAMES = [
    'prior_payments',
    'vendor_amount_ratio',
    'payments_30d_before',
    'previous_30d_payments',
    'frequency_ratio',
    'amount_log',
    'hour_sin',
    'hour_cos',
]


def main() -> None:
    with MongoClient(os.environ['MONGO_URI']) as client:
        db = client[os.environ.get('MONGO_DB', 'path_government')]
        dataset = db.settings.find_one({'_id': 'active_dataset_id'})['value']
        job = db.financial_detection_jobs.find_one({'dataset_id': dataset, 'status': 'completed'}, {'_id': 0})
        if not job:
            raise ValueError('A completed full national historical feature pass is required')
        if job.get('national_ml', {}).get('status') == 'completed':
            print('Existing national research result preserved.')
            return
        started = time.perf_counter()
        path = ROOT / (job['id'] + '.sqlite3')
        protocol = {
            'schema': 'national-observable-v1',
            'feature_names': NAMES,
            'algorithms': ['if', 'eif', 'dif'],
            'seed': 42,
            'train_through': '2021-03-31',
            'validation_through': '2023-03-31',
            'test_through': job['cutoff'],
            'threshold_rule': 'validation empirical 95th percentile; no label optimization',
            'trees': 32,
            'samples_per_tree': 128,
            'dif_representations': 2,
            'dif_hidden_dim': 16,
            'dif_dimension': 8,
            'scope': 'Full eligible population, no reservoir/subset exclusion. '
            'Tree sampling is intrinsic to the algorithms.',
        }
        (ROOT / (job['id'] + '-ml-protocol.json')).write_text(
            json.dumps(protocol, indent=2), encoding='utf-8'
        )
        db.financial_detection_jobs.update_one(
            {'id': job['id']},
            {
                '$set': {
                    'national_ml': {
                        'status': 'running',
                        'stage': 'materializing disk-backed feature matrix',
                        'protocol_checksum': checksum(protocol),
                    }
                }
            },
        )
        with closing(sqlite3.connect(path)) as disk:
            count = disk.execute('SELECT COUNT(*) FROM snapshots').fetchone()[0]
            matrix = np.memmap(
                ROOT / (job['id'] + '-observable-v1.f64'),
                mode='w+',
                dtype='float64',
                shape=(count, len(NAMES)),
            )
            days, ids = [], []
            cursor = disk.execute('SELECT id,day,payload FROM snapshots ORDER BY seq')
            offset = 0
            while batch := cursor.fetchmany(500):
                source = {
                    r['id']: r
                    for r in db.ecosystem_financial_transactions.find(
                        {'dataset_id': dataset, 'id': {'$in': [r[0] for r in batch]}},
                        {'_id': 0, 'id': 1, 'amount_paise': 1, 'hour': 1},
                    )
                }
                for identity, day, payload in batch:
                    row = source[identity]
                    values = json.loads(payload)['values'] | {
                        'amount_log': math.log1p(abs(row['amount_paise'])),
                        'hour_sin': math.sin(row['hour'] * math.tau / 24),
                        'hour_cos': math.cos(row['hour'] * math.tau / 24),
                    }
                    matrix[offset] = [np.nan if values.get(key) is None else values[key] for key in NAMES]
                    days.append(day)
                    ids.append(identity)
                    offset += 1
                db.financial_detection_jobs.update_one(
                    {'id': job['id']}, {'$set': {'national_ml.processed': offset}}
                )
            train_ids = np.asarray([i for i, day in enumerate(days) if day <= protocol['train_through']])
            val_ids = np.asarray(
                [
                    i
                    for i, day in enumerate(days)
                    if protocol['train_through'] < day <= protocol['validation_through']
                ]
            )
            test_ids = np.asarray(
                [
                    i
                    for i, day in enumerate(days)
                    if protocol['validation_through'] < day <= protocol['test_through']
                ]
            )
            assert len(train_ids) + len(val_ids) + len(test_ids) == count == job['eligible']
            assert len(train_ids) and len(val_ids) and len(test_ids)
            disk.execute(
                'CREATE TABLE IF NOT EXISTS model_scores '
                '(model TEXT, entity_id TEXT, score REAL, PRIMARY KEY(model,entity_id))'
            )
            results = []
            for algorithm in protocol['algorithms']:
                db.financial_detection_jobs.update_one(
                    {'id': job['id']},
                    {'$set': {'national_ml.stage': 'fitting full training partition: ' + algorithm}},
                )
                config = ResearchRun(
                    n_estimators=32,
                    max_samples=128,
                    seed=42,
                    representations=2,
                    hidden_dim=16,
                    representation_dim=8,
                )
                timer = time.perf_counter()
                state = fit_detector(matrix[train_ids], algorithm, config)
                fit_seconds = time.perf_counter() - timer
                reference = np.sort(
                    np.concatenate(
                        [
                            score_detector(matrix[val_ids[i : i + 500]], state)
                            for i in range(0, len(val_ids), 500)
                        ]
                    )
                ).tolist()
                artifact_id = checksum([dataset, protocol, algorithm])[:32]
                artifact_hash, size = save_artifact(
                    artifact_id,
                    {
                        'detector': state,
                        'feature_names': NAMES,
                        'feature_version': protocol['schema'],
                        'validation_reference': reference,
                    },
                )
                timer = time.perf_counter()
                alerts = 0
                for start in range(0, count, 500):
                    scores = normalize(score_detector(matrix[start : start + 500], state), reference)
                    alerts += int(np.sum(scores > 0.95))
                    disk.executemany(
                        'INSERT OR REPLACE INTO model_scores VALUES (?,?,?)',
                        [(algorithm, ids[start + i], float(value)) for i, value in enumerate(scores)],
                    )
                    disk.commit()
                    db.financial_detection_jobs.update_one(
                        {'id': job['id']},
                        {
                            '$set': {
                                'national_ml.scored': start + len(scores),
                                'national_ml.stage': 'scoring full population: ' + algorithm,
                            }
                        },
                    )
                results.append(
                    {
                        'algorithm': algorithm,
                        'fit_observations': len(train_ids),
                        'validation_observations': len(val_ids),
                        'test_observations': len(test_ids),
                        'inference_observations': count,
                        'threshold': 0.95,
                        'alerts': alerts,
                        'training_seconds': fit_seconds,
                        'inference_seconds': time.perf_counter() - timer,
                        'artifact_id': artifact_id,
                        'artifact_checksum': artifact_hash,
                        'artifact_bytes': size,
                    }
                )
            report = {
                'status': 'completed',
                'stage': 'full eligible train/validation/test scoring completed',
                'dataset_id': dataset,
                'protocol': protocol,
                'models': results,
                'eligible': count,
                'processed': count,
                'duration_seconds': time.perf_counter() - started,
                'registered_at': now(),
                'precision': None,
                'recall': None,
                'f1': None,
                'promotion': 'blocked; no independent national labelled efficacy assessment',
                'limitations': 'Eight observable features, not the full forensic catalogue. '
                'No national ground-truth labels were read. Validation/test observations never fit '
                'preprocessors or forests. Same-day history excluded. Local score spool/artifacts '
                'remain experimental; no production alerts or automatic cases.',
            }
            db.financial_detection_jobs.update_one({'id': job['id']}, {'$set': {'national_ml': report}})
            (Path(__file__).resolve().parents[2] / '.local/level4-2-national-ml.json').write_text(
                json.dumps(report, indent=2), encoding='utf-8'
            )
            print(json.dumps(report, default=str), flush=True)


if __name__ == '__main__':
    main()
