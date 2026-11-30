"""Disk-backed national observation pass. No training or test-label access occurs here."""

import json
import sqlite3
import time
import uuid
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from pymongo import ReplaceOne
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.government.finance import FinancialIntelligence
from app.government.financial_detection import UNAVAILABLE, VERSION, detect
from app.government.investigations import checksum, now
from app.schemas.intelligence import FinancialFilters

ROOT = Path(__file__).resolve().parents[3] / '.local' / 'national-detection'


def start(db: Database[Any], dataset: str, cutoff: date) -> dict[str, Any]:
    db.financial_detection_jobs.create_index([('dataset_id', 1), ('id', 1)], unique=True)
    db.financial_observations.create_index([('dataset_id', 1), ('id', 1)], unique=True)
    db.national_feature_snapshots.create_index([('dataset_id', 1), ('id', 1)], unique=True)
    identity = checksum([dataset, VERSION, cutoff.isoformat()])
    previous = db.financial_detection_jobs.find_one({'id': identity}, {'_id': 0})
    if previous and previous['status'] == 'completed':
        raise HTTPException(409, 'This immutable national pass is already complete')
    if previous and previous['status'] in {'queued', 'running'}:
        raise HTTPException(409, 'National pass is already queued/running')
    row = {
        'id': identity,
        'dataset_id': dataset,
        'version': VERSION,
        'cutoff': cutoff.isoformat(),
        'status': 'queued',
        'processed': 0,
        'created_at': now(),
        'attempt': uuid.uuid4().hex,
    }
    try:
        db.financial_detection_jobs.update_one(
            {'id': identity, 'status': {'$nin': ['queued', 'running', 'completed']}},
            {'$set': row},
            upsert=True,
        )
    except DuplicateKeyError as exc:
        raise HTTPException(409, 'National pass was already claimed') from exc
    return row


def execute(db: Database[Any], identity: str) -> None:
    job = db.financial_detection_jobs.find_one({'id': identity}, {'_id': 0})
    if not job:
        return
    dataset = job['dataset_id']
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / (identity + '.sqlite3')
    timer = time.perf_counter()
    db.financial_detection_jobs.update_one(
        {'id': identity},
        {'$set': {'status': 'running', 'stage': 'streaming eligible cash in historical order'}},
    )
    try:
        with closing(sqlite3.connect(path)) as disk:
            disk.execute(
                'CREATE TABLE IF NOT EXISTS snapshots (seq INTEGER PRIMARY KEY, id '
                'TEXT UNIQUE, day TEXT, payload TEXT, observations TEXT)'
            )
            disk.execute(
                'CREATE TABLE IF NOT EXISTS history (id TEXT PRIMARY KEY, vendor '
                'TEXT, invoice TEXT, contract TEXT, payment TEXT, day TEXT, amount '
                'INTEGER)'
            )
            for field in ('vendor', 'invoice', 'contract', 'payment'):
                disk.execute(f'CREATE INDEX IF NOT EXISTS history_{field} ON history({field},day)')
            service = FinancialIntelligence(
                db, FinancialFilters(dataset_id=dataset, as_of=date.fromisoformat(job['cutoff']))
            )
            pipeline = service.cash_pipeline()
            count = list(service.cash_collection.aggregate(pipeline + [{'$count': 'n'}]))
            eligible = count[0]['n'] if count else 0
            source_count = db.ecosystem_financial_transactions.count_documents({'dataset_id': dataset})
            done = disk.execute('SELECT COUNT(*) FROM snapshots').fetchone()[0]
            last = disk.execute('SELECT day,id FROM snapshots ORDER BY seq DESC LIMIT 1').fetchone()
            resume = (
                []
                if not last
                else [
                    {
                        '$match': {
                            '$or': [
                                {'effective_from': {'$gt': last[0]}},
                                {'effective_from': last[0], 'id': {'$gt': last[1]}},
                            ]
                        }
                    }
                ]
            )
            cursor = service.cash_collection.aggregate(
                pipeline
                + resume
                + [{'$sort': {'effective_from': 1, 'id': 1}}, {'$project': {'_id': 0, '_payments': 0}}],
                allowDiskUse=True,
                batchSize=200,
            )
            db.financial_detection_jobs.update_one(
                {'id': identity},
                {
                    '$set': {
                        'source_count': source_count,
                        'eligible': eligible,
                        'excluded': source_count - eligible,
                        'processed': done,
                    }
                },
            )
            batch = []
            for row in cursor:
                batch.append(row)
                if len(batch) == 200:
                    done = process_batch(db, disk, job, batch, done)
                    batch = []
            if batch:
                done = process_batch(db, disk, job, batch, done)
            # Replay the persisted spool on resume too: deterministic IDs make publication idempotent.
            publish(db, disk, job, 0)
            if done != eligible:
                raise ValueError(
                    'Eligible source population changed during processing; preserve job for review'
                )
            report = {
                'status': 'completed',
                'stage': 'full eligible population processed',
                'processed': done,
                'source_count': source_count,
                'eligible': eligible,
                'excluded': source_count - eligible,
                'training_count': 0,
                'validation_count': 0,
                'testing_count': 0,
                'inference_count': done,
                'counts_notice': (
                    'Deterministic/contextual observation inference only. No national '
                    'ML fitting or efficacy measurement.'
                ),
                'observation_count': db.financial_observations.count_documents(
                    {'dataset_id': dataset, 'job_id': identity}
                ),
                'duration_seconds': time.perf_counter() - timer,
                'completed_at': now(),
                'unavailable_rules': UNAVAILABLE,
                'limitations': (
                    'Historical features exclude same-day prior events; batch source '
                    'joins use observation-date validity. Context/temporal flags are '
                    'experimental and unpromoted. Graph/compliance/procurement '
                    'channels remain separate bounded evidence explorers, not full '
                    'national inference.'
                ),
            }
            db.financial_detection_jobs.update_one({'id': identity}, {'$set': report})
    except Exception as error:
        db.financial_detection_jobs.update_one(
            {'id': identity},
            {
                '$set': {
                    'status': 'failed',
                    'stage': 'Stopped safely; resume the same version',
                    'error_type': type(error).__name__,
                }
            },
        )
        raise


def process_batch(
    db: Database[Any], disk: sqlite3.Connection, job: dict[str, Any], batch: list[dict[str, Any]], done: int
) -> int:
    dataset = job['dataset_id']
    mappings: dict[str, dict[str, Any]] = {}
    for kind, field, collection in [
        ('invoice', 'invoice_id', 'invoices'),
        ('payment', 'payment_id', 'payments'),
        ('contract', 'contract_id', 'contracts'),
    ]:
        ids = list({row[field] for row in batch if row.get(field)})
        mappings[kind] = {
            row['id']: row
            for row in db['ecosystem_' + collection].find(
                {'dataset_id': dataset, 'id': {'$in': ids}}, {'_id': 0}
            )
        }
    measurements = [
        row['measurement_id'] for row in mappings['invoice'].values() if row.get('measurement_id')
    ]
    mappings['measurement'] = {
        row['id']: row
        for row in db.ecosystem_measurement_entries.find(
            {'dataset_id': dataset, 'id': {'$in': measurements}}, {'_id': 0}
        )
    }
    allocations: dict[str, list[dict[str, Any]]] = {}
    for row in db.ecosystem_payment_allocations.find(
        {'dataset_id': dataset, 'payment_id': {'$in': list(mappings['payment'])}}, {'_id': 0}
    ):
        allocations.setdefault(row['payment_id'], []).append(row)
    for row in batch:
        day, amount = row['effective_from'], abs(row['amount_paise'])
        context: dict[str, Any] = {}
        for kind, field in [
            ('invoice', 'invoice_id'),
            ('payment', 'payment_id'),
            ('contract', 'contract_id'),
        ]:
            candidate = mappings[kind].get(row.get(field, ''))
            context[kind] = (
                candidate
                if candidate
                and candidate.get('recorded_at', '9999') <= day
                and candidate['effective_from'] <= day
                else None
            )
        invoice = context.get('invoice')
        candidate = mappings['measurement'].get(invoice.get('measurement_id', '')) if invoice else None
        context['measurement'] = (
            candidate
            if candidate
            and candidate.get('recorded_at', '9999') <= day
            and candidate['effective_from'] <= day
            else None
        )
        context['allocations'] = [
            r
            for r in allocations.get(row.get('payment_id', ''), [])
            if r.get('recorded_at', '9999') <= day and r['effective_from'] <= day
        ]
        for kind, field in [('invoice', 'invoice_id'), ('contract', 'contract_id')]:
            context[kind + '_paid_before'] = disk.execute(
                f'SELECT COALESCE(SUM(amount),0) FROM history WHERE {kind}=? AND day<?',  # noqa: S608 -- fixed fields
                (row.get(field, ''), day),
            ).fetchone()[0]
        duplicate = disk.execute(
            'SELECT id FROM history WHERE payment=? LIMIT 1', (row.get('payment_id', ''),)
        ).fetchone()
        context['duplicate_payment_id'] = duplicate[0] if duplicate else None
        if row.get('original_transaction_id'):
            context['reversal_original'] = db.ecosystem_financial_transactions.find_one(
                {'dataset_id': dataset, 'id': row['original_transaction_id'], 'recorded_at': {'$lte': day}},
                {'_id': 0},
            )
        context['completeness'] = {
            key: context[key] is not None for key in ('invoice', 'payment', 'contract', 'measurement')
        }
        observations = detect(row, context)
        history = disk.execute(
            'SELECT COUNT(*),COALESCE(AVG(amount),0) FROM history WHERE vendor=? AND day<?',
            (row.get('contractor_id', ''), day),
        ).fetchone()
        recent = disk.execute(
            "SELECT COUNT(*) FROM history WHERE vendor=? AND day<? AND day>=date(?,'-30 days')",
            (row.get('contractor_id', ''), day, day),
        ).fetchone()[0]
        previous_window = disk.execute(
            (
                "SELECT COUNT(*) FROM history WHERE vendor=? AND day<date(?,'-30 "
                "days') AND day>=date(?,'-60 days')"
            ),
            (row.get('contractor_id', ''), day, day),
        ).fetchone()[0]
        values = {
            'prior_payments': history[0],
            'vendor_amount_ratio': amount / history[1] if history[1] else None,
            'payments_30d_before': recent,
            'previous_30d_payments': previous_window,
            'frequency_ratio': recent / max(previous_window, 1),
        }
        for channel, condition, observed, baseline in [
            (
                'contextual_statistical',
                history[0] >= 5 and history[1] > 0 and amount / history[1] >= 3,
                amount,
                history[1],
            ),
            ('temporal', recent >= 3 and recent >= 3 * max(previous_window, 1), recent, previous_window),
        ]:
            if condition:
                observations.append(
                    {
                        'detector_id': channel,
                        'detector_version': VERSION,
                        'channel': channel,
                        'entity_type': 'transactions',
                        'entity_id': row['id'],
                        'observation_date': day,
                        'raw_output': observed,
                        'comparison': baseline,
                        'normalized_score': None,
                        'evidence': [{'kind': 'transactions', 'id': row['id']}],
                        'contractor_id': row.get('contractor_id'),
                        'agency_id': row.get('agency_id'),
                        'department_id': row.get('department_id'),
                        'historical_context': 'Strictly earlier known observations; no same-day history',
                        'data_completeness': context['completeness'],
                        'limitations': (
                            'Unpromoted statistical observation, not an accounting violation; '
                            'opportunity/seasonal adjustment unavailable.'
                        ),
                    }
                )
        for observation in observations:
            observation.update(
                id=checksum([job['id'], row['id'], observation['detector_id']]),
                dataset_id=dataset,
                job_id=job['id'],
                detected_at=now(),
            )
        done += 1
        snapshot = {
            'id': checksum([job['id'], row['id']]),
            'dataset_id': dataset,
            'job_id': job['id'],
            'entity_id': row['id'],
            'observation_date': day,
            'version': VERSION,
            'values': values,
            'source_checksum': checksum(row),
            'source': {'kind': 'transactions', 'id': row['id']},
        }
        disk.execute(
            'INSERT INTO snapshots VALUES (?,?,?,?,?)',
            (done, row['id'], day, json.dumps(snapshot), json.dumps(observations)),
        )
        if (
            row['transaction_type'] in {'final_expenditure', 'external_payment'}
            and row.get('recorded_at', '9999') <= day
        ):
            disk.execute(
                'INSERT INTO history VALUES (?,?,?,?,?,?,?)',
                (
                    row['id'],
                    row.get('contractor_id', ''),
                    row.get('invoice_id', ''),
                    row.get('contract_id', ''),
                    row.get('payment_id', ''),
                    day,
                    amount,
                ),
            )
    disk.commit()
    publish(db, disk, job, done - len(batch))
    db.financial_detection_jobs.update_one(
        {'id': job['id']},
        {
            '$set': {
                'processed': done,
                'stage': 'extracting historical financial observations',
                'updated_at': now(),
            }
        },
    )
    return done


def publish(db: Database[Any], disk: sqlite3.Connection, job: dict[str, Any], after: int) -> None:
    rows = disk.execute('SELECT payload,observations FROM snapshots WHERE seq>? ORDER BY seq', (after,))
    while batch := rows.fetchmany(200):
        features, observations = [], []
        for payload, found in batch:
            snapshot = json.loads(payload)
            features.append(
                ReplaceOne({'dataset_id': job['dataset_id'], 'id': snapshot['id']}, snapshot, upsert=True)
            )
            for item in json.loads(found):
                observations.append(
                    ReplaceOne({'dataset_id': job['dataset_id'], 'id': item['id']}, item, upsert=True)
                )
        db.national_feature_snapshots.bulk_write(features, ordered=False)
        if observations:
            db.financial_observations.bulk_write(observations, ordered=False)
