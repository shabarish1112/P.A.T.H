"""Restricted, read-only diagnostics of the preserved failed benchmark."""

from collections import Counter
from typing import Any

import numpy as np
from pymongo.database import Database

from app.government.finance import FinancialIntelligence
from app.government.forensic_features import SCHEMAS, VERSION
from app.schemas.intelligence import FinancialFilters
from app.services.forensic_service import load_artifact, now


def feature_quality(rows: list[dict[str, Any]], names: list[str]) -> dict[str, Any]:
    output: dict[str, Any] = {}
    columns = []
    for name in names:
        values = np.asarray(
            [np.nan if row['values'].get(name) is None else row['values'][name] for row in rows], dtype=float
        )
        columns.append(values)
        finite = values[np.isfinite(values)]
        output[name] = {
            'dtype': 'numeric',
            'observations': len(values),
            'missing': int(np.isnan(values).sum()),
            'invalid': int(np.isinf(values).sum()),
            'missing_fraction': float(np.isnan(values).mean()) if len(values) else None,
            'minimum': float(finite.min()) if len(finite) else None,
            'maximum': float(finite.max()) if len(finite) else None,
            'quantiles': np.quantile(finite, [0.05, 0.25, 0.5, 0.75, 0.95]).tolist() if len(finite) else [],
            'variance': float(finite.var()) if len(finite) else None,
            'cardinality': len(np.unique(finite)),
            'constant': len(np.unique(finite)) <= 1,
        }
    redundant = []
    for left in range(len(names)):
        for right in range(left + 1, len(names)):
            valid = np.isfinite(columns[left]) & np.isfinite(columns[right])
            if valid.sum() > 2 and np.std(columns[left][valid]) > 0 and np.std(columns[right][valid]) > 0:
                correlation = float(np.corrcoef(columns[left][valid], columns[right][valid])[0, 1])
                if abs(correlation) >= 0.95:
                    redundant.append(
                        {'first': names[left], 'second': names[right], 'correlation': correlation}
                    )
    return {
        'features': output,
        'high_correlations': redundant,
        'notice': 'Diagnostic distributions, never fitted preprocessing or test-guided feature selection.',
    }


def audit(db: Database[Any], evaluator: Database[Any], original: dict[str, Any]) -> dict[str, Any]:
    dataset = original['job']['dataset_id']
    labels = list(evaluator.ecosystem_anomaly_ground_truth.find({'dataset_id': dataset}, {'_id': 0}))
    identities = [row.get('transaction_id') or row.get('entity_id') for row in labels]
    positive_ids = {identity for identity in identities if identity}
    transactions = {
        row['id']: row
        for row in db.ecosystem_financial_transactions.find(
            {'dataset_id': dataset, 'id': {'$in': sorted(positive_ids)}}, {'_id': 0}
        )
    }
    all_versions = list(
        evaluator.ecosystem_anomaly_ground_truth.aggregate(
            [{'$group': {'_id': '$dataset_id', 'scenarios': {'$sum': 1}}}]
        )
    )
    service = FinancialIntelligence(db, FinancialFilters(dataset_id=dataset))
    pipeline = service.cash_pipeline() + [
        {'$match': {'id': {'$in': sorted(positive_ids)}}},
        {'$project': {'_id': 0, 'id': 1}},
    ]
    eligible = {row['id'] for row in service.cash_collection.aggregate(pipeline)}
    snapshots = list(
        db.forensic_features.find(
            {'dataset_id': dataset, 'entity_type': 'transactions', 'feature_version': VERSION}, {'_id': 0}
        )
    )
    snapshot_entities = {row['entity_id'] for row in snapshots}
    reports = []
    original_evaluated: set[str] = set()
    partition_survival: dict[str, Any] = {}
    quality = {}
    for model in original['models']:
        artifact = load_artifact(model)
        stored = {
            row['id']: row
            for row in db.forensic_features.find(
                {'dataset_id': dataset, 'id': {'$in': sum(artifact['split_snapshot_ids'].values(), [])}},
                {'_id': 0},
            )
        }
        splits = {}
        for name, ids in artifact['split_snapshot_ids'].items():
            rows = [stored[sid] for sid in ids]
            truth = [row['entity_id'] in positive_ids for row in rows]
            original_evaluated.update(row['entity_id'] for row in rows)
            splits[name] = {
                'observations': len(rows),
                'positives': sum(truth),
                'explicit_negatives': 0,
                'unlabelled': len(rows) - sum(truth),
                'scoring_negative_assumption': (
                    'Original evaluator treated every unlabelled generator row as negative'
                ),
            }
            if name not in quality:
                quality[name] = feature_quality(rows, list(SCHEMAS['transactions']))
                partition_survival[name] = splits[name]
            if name == 'test':
                raw = np.asarray(artifact['raw_scores'][name])
                normalized = np.asarray(artifact['scores'][name])
                order = np.argsort(-raw, kind='stable')
                ranks = {int(index): rank + 1 for rank, index in enumerate(order)}
                positive_details = []
                prep = artifact['detector']['preprocessor']
                for index, row in enumerate(rows):
                    if not truth[index]:
                        continue
                    entity = transactions[row['entity_id']]
                    positive_details.append(
                        {
                            'entity_id': row['entity_id'],
                            'snapshot_id': row['id'],
                            'dataset_aligned': row['dataset_id'] == entity['dataset_id'] == dataset,
                            'source_hour': entity.get('hour'),
                            'observation_date': row['observation_date'],
                            'raw_score': float(raw[index]),
                            'normalized_score': float(normalized[index]),
                            'rank': ranks[index],
                            'threshold': artifact['threshold'],
                            'detected': bool(normalized[index] > artifact['threshold']),
                            'hour_feature_present': any(
                                'hour' in feature for feature in artifact['feature_names']
                            ),
                            'missing_features': row['missing_features'],
                            'imputed_features': [
                                artifact['feature_names'][col]
                                for col in prep['keep']
                                if row['values'][artifact['feature_names'][col]] is None
                            ],
                            'values': row['values'],
                            'source_evidence': {'kind': 'transactions', 'id': entity['id']},
                        }
                    )
                histograms = {}
                for label, mask in [('positive', np.asarray(truth)), ('unlabelled', ~np.asarray(truth))]:
                    counts, edges = np.histogram(normalized[mask], bins=np.linspace(0, 1, 11))
                    histograms[label] = {'counts': counts.tolist(), 'edges': edges.tolist()}
                splits[name].update(
                    positive_details=positive_details,
                    histograms=histograms,
                    raw_scores=raw.tolist(),
                    normalized_scores=normalized.tolist(),
                    finite_scores=bool(np.isfinite(raw).all() and np.isfinite(normalized).all()),
                )
        prior = next(item for item in original['evaluations'] if item['model_id'] == model['id'])
        reports.append(
            {
                'model_id': model['id'],
                'algorithm': model['algorithm'],
                'splits': splits,
                'preserved_evaluation': prior,
                'preprocessing': artifact['detector']['preprocessor'],
                'score_direction': 'higher is more unusual; verified by detector regressions',
            }
        )
    evaluated_positives = positive_ids & original_evaluated
    return {
        'id': 'original-zero-recall-diagnostic-v1',
        'dataset_id': dataset,
        'recorded_at': now(),
        'source_transactions': db.ecosystem_financial_transactions.count_documents({'dataset_id': dataset}),
        'ground_truth': {
            'scenario_records': len(labels),
            'unique_positive_transactions': len(positive_ids),
            'duplicates': len(identities) - len(set(identities)),
            'unresolved_references': sorted(positive_ids - transactions.keys()),
            'categories': dict(Counter(row.get('scenario', 'unspecified') for row in labels)),
            'financial_years': dict(
                Counter(row.get('financial_year', 'unspecified') for row in transactions.values())
            ),
            'dataset_versions': all_versions,
            'independently_labeled_grains': ['transactions'],
            'affected_context_not_independent_labels': {
                field: len({row[field] for row in transactions.values() if row.get(field)})
                for field in ('invoice_id', 'contractor_id', 'project_id', 'agency_id')
            },
            'scenario_group_metadata': 'Not supplied; category is not an independent scenario group',
        },
        'survival': {
            'protected_unique': len(positive_ids),
            'source_aligned': len(positive_ids & transactions.keys()),
            'eligible_settled_cash': len(positive_ids & eligible),
            'available_snapshot_entities': len(positive_ids & snapshot_entities),
            'sampled_original_evaluation': len(evaluated_positives),
            'excluded_by_sampling': len((positive_ids & eligible) - evaluated_positives),
            'excluded_by_preprocessing_rows': 0,
            'excluded_by_evaluation_join': 0,
            'partitions': partition_survival,
            'sampling_policy': '300 hash-reservoir observations per split from 200000 source transactions',
        },
        'models': reports,
        'feature_quality': quality,
        'confirmed': [
            'The source label is unusual processing hour, but processing-hour features were absent.',
            'The original five-positive test set is diagnostic only after inspection.',
            'Unlabelled rows were assumed negative; this is not verified normality.',
            'Threshold changes alone cannot establish observability or scientific validity.',
        ],
        'unverified': [
            'Broader real-world anomaly detection quality',
            'Independent scenario-group generalization',
        ],
    }
