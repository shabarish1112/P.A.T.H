"""Point-in-time features with an explicit allowlist; protected labels are never queried."""

import hashlib
import json
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from fastapi import HTTPException
from pymongo.database import Database

from app.government.finance import FinancialIntelligence, ratio
from app.government.workflows import business_today
from app.schemas.intelligence import FinancialFilters, SnapshotRequest

FEATURE_VERSION = 'point-in-time-v2'
FEATURE_NAMES = (
    'amount_log',
    'vendor_prior_mean_ratio',
    'payments_7d',
    'payments_30d',
    'payments_90d',
    'payments_365d',
)


def feature_snapshot(db: Database[Any], body: SnapshotRequest) -> dict[str, Any]:
    if body.known_as_of > body.observation_date or body.observation_date > business_today():
        raise HTTPException(422, 'Knowledge cutoff must not exceed the observation date or today')
    filters = FinancialFilters(as_of=body.observation_date, known_as_of=body.known_as_of)
    current = FinancialIntelligence(db, filters)
    collection = {
        'transactions': 'financial_transactions',
        'contractors': 'contractors',
        'projects': 'projects',
        'agencies': 'government_organizations',
    }[body.entity_type]
    entity = db[f'ecosystem_{collection}'].find_one(
        {
            'dataset_id': current.dataset_id,
            'id': body.entity_id,
            'effective_from': {'$lte': body.observation_date.isoformat()},
            'recorded_at': {'$lte': body.known_as_of.isoformat()},
        },
        {'_id': 0},
    )
    if not entity:
        raise HTTPException(404, 'Entity unavailable at the observation/knowledge cutoff')
    values: dict[str, float | int | None] = {}
    lineage = [entity['id']]
    if body.entity_type == 'transactions':
        prior_day = body.observation_date - timedelta(days=1)
        history = FinancialIntelligence(
            db,
            FinancialFilters(
                contractor_id=entity['contractor_id'],
                as_of=prior_day,
                known_as_of=min(body.known_as_of, prior_day),
            ),
        )
        prior_pipeline = history.cash_pipeline() + [
            {
                '$match': {
                    'transaction_type': {'$in': ['final_expenditure', 'external_payment']},
                }
            }
        ]
        amounts = list(
            history.cash_collection.aggregate(
                prior_pipeline
                + [
                    {'$group': {'_id': None, 'sum': {'$sum': '$amount_paise'}, 'count': {'$sum': 1}}},
                ]
            )
        )
        prior = amounts[0] if amounts else {'sum': 0, 'count': 0}
        values['amount_log'] = math.log1p(abs(entity['amount_paise']))
        values['vendor_prior_mean_ratio'] = ratio(abs(entity['amount_paise']) * prior['count'], prior['sum'])
        for days in (7, 30, 90, 365):
            pipeline = prior_pipeline + [
                {
                    '$match': {
                        'effective_from': {'$gte': (body.observation_date - timedelta(days=days)).isoformat()}
                    }
                },
                {'$count': 'value'},
            ]
            rows = list(history.cash_collection.aggregate(pipeline))
            values[f'payments_{days}d'] = rows[0]['value'] if rows else 0
        lineage.append('prior outgoing settled contractor payments: strictly before observation calendar day')
    else:
        key = {'contractors': 'contractor_id', 'projects': 'project_id', 'agencies': 'agency_id'}[
            body.entity_type
        ]
        scope = FinancialFilters(
            **{key: body.entity_id}, as_of=body.observation_date, known_as_of=body.known_as_of
        )
        metrics = FinancialIntelligence(db, scope).expenditure()
        values.update(metrics)
    content = {
        'dataset_id': current.dataset_id,
        'entity_type': body.entity_type,
        'entity_id': body.entity_id,
        'observation_date': body.observation_date.isoformat(),
        'known_as_of': body.known_as_of.isoformat(),
        'feature_version': FEATURE_VERSION,
        'values': values,
        'source_lineage': lineage,
        'missing_features': [key for key, value in values.items() if value is None],
    }
    identity = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
    row = content | {'id': identity, 'calculated_at': datetime.now(UTC).isoformat()}
    db.intelligence_feature_snapshots.create_index([('dataset_id', 1), ('id', 1)], unique=True)
    db.intelligence_feature_snapshots.update_one(
        {'dataset_id': current.dataset_id, 'id': identity}, {'$setOnInsert': row}, upsert=True
    )
    return (
        db.intelligence_feature_snapshots.find_one(
            {'dataset_id': current.dataset_id, 'id': identity}, {'_id': 0}
        )
        or row
    )


def model_matrix(snapshots: list[dict[str, Any]]) -> np.ndarray:
    if len({row['dataset_id'] for row in snapshots}) > 1:
        raise ValueError('Model input cannot mix datasets')
    if any(
        row['entity_type'] != 'transactions' or row['feature_version'] != FEATURE_VERSION for row in snapshots
    ):
        raise ValueError('The existing model adapter requires compatible transaction snapshots')
    if any(any(row['values'].get(key) is None for key in FEATURE_NAMES) for row in snapshots):
        raise ValueError('Missing values require an explicit training-only imputation policy')
    return np.array([[row['values'][key] for key in FEATURE_NAMES] for row in snapshots], dtype=np.float64)


def chronological_split(snapshots: list[dict[str, Any]], train_through: str) -> dict[str, Any]:
    if len({row['dataset_id'] for row in snapshots}) > 1:
        raise ValueError('Chronological evaluation cannot mix datasets')
    if any(row['known_as_of'] > row['observation_date'] for row in snapshots):
        raise ValueError('Snapshot contains knowledge after its observation date')
    ordered = sorted(snapshots, key=lambda row: (row['observation_date'], row['id']))
    return {
        'train_ids': [row['id'] for row in ordered if row['observation_date'] <= train_through],
        'evaluation_ids': [row['id'] for row in ordered if row['observation_date'] > train_through],
        'train_through': train_through,
        'feature_version': FEATURE_VERSION,
        'notice': 'Date groups are not randomly mixed. Protected ground truth is excluded.',
    }
