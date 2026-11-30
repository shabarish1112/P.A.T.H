"""Validate twenty real point-in-time snapshots and existing model input compatibility."""

import json
from datetime import date
from pathlib import Path

import numpy as np

from app.db.mongo import get_db
from app.government.active import selected_dataset
from app.government.features import FEATURE_VERSION, chronological_split, feature_snapshot, model_matrix
from app.ml.engine import run_model
from app.schemas.enums import ModelName
from app.schemas.intelligence import SnapshotRequest


def main() -> None:
    db = get_db()
    dataset = selected_dataset(db)
    snapshots = []
    query = {'dataset_id': dataset}
    for row in (
        db.ecosystem_financial_transactions.find(query, {'_id': 0}).sort('effective_from', -1).limit(100)
    ):
        observed = max(row['effective_from'], row['recorded_at'])
        snapshot = feature_snapshot(
            db,
            SnapshotRequest(
                entity_type='transactions',
                entity_id=row['id'],
                observation_date=date.fromisoformat(observed),
                known_as_of=date.fromisoformat(observed),
            ),
        )
        if not snapshot['missing_features']:
            snapshots.append(snapshot)
        if len(snapshots) == 20:
            break
    if len(snapshots) != 20:
        raise ValueError('The configured demonstration needs twenty complete snapshots for this smoke test')
    observations = sorted({row['observation_date'] for row in snapshots})
    if len(observations) < 2:
        raise ValueError('A chronological smoke test requires distinct observation dates')
    split = chronological_split(snapshots, observations[(len(observations) - 1) // 2])
    train = [row for row in snapshots if row['id'] in split['train_ids']]
    evaluation = [row for row in snapshots if row['id'] in split['evaluation_ids']]
    if len(train) < 2 or not evaluation:
        raise ValueError('Chronological training/evaluation partitions are insufficient')
    matrix = model_matrix(train)
    models = {}
    for model in (
        ModelName.isolation_forest,
        ModelName.extended_isolation_forest,
        ModelName.deep_isolation_forest,
    ):
        result = run_model(matrix, model, top_k=2, n_estimators=16, random_state=42, n_jobs=1)
        if not np.isfinite(result.scores).all():
            raise ValueError('Existing model produced nonfinite training scores')
        models[model.value] = {'input_shape': list(matrix.shape), 'finite_training_scores': True}
    report = {
        'dataset_id': dataset,
        'feature_version': FEATURE_VERSION,
        'verified_snapshots': len(snapshots),
        'train_count': len(train),
        'evaluation_count': len(evaluation),
        'chronological_split': split,
        'compatibility': models,
        'notice': (
            'IF and existing EIF-lite/DIF-lite input smoke only; not held-out accuracy or fraud validation.'
        ),
    }
    output = Path('.local')
    output.mkdir(exist_ok=True)
    (output / 'level3-feature-verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (output / 'level3-feature-split.json').write_text(
        json.dumps(
            {'metadata': report, 'train': train, 'evaluation': evaluation},
            indent=2,
        ),
        encoding='utf-8',
    )
    print(json.dumps({key: value for key, value in report.items() if key != 'chronological_split'}))


if __name__ == '__main__':
    main()
