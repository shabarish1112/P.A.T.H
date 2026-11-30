"""Single bounded confirmation protocol. Builder/evaluator URIs must be privately configured."""

import json
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
from pymongo import MongoClient

from app.government.investigations import checksum, now
from app.government.research_benchmark import construct
from app.ml.forensic_models import fit_detector, normalize, score_detector
from app.ml.hybrid_research import (
    BENCHMARK,
    NAMES,
    VERSION,
    channels,
    evaluate_channel,
    features,
    validation_selection,
)
from app.schemas.forensics import ResearchRun
from app.services.forensic_service import save_artifact


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    database = os.environ.get('MONGO_DB', 'path_government')
    with (
        MongoClient(os.environ['MONGO_URI']) as runtime,
        MongoClient(os.environ['FORENSIC_EVALUATION_MONGO_URI']) as evaluator,
        MongoClient(os.environ['PATH_RESEARCH_BUILDER_URI']) as builder,
    ):
        db, protected, maintenance = runtime[database], evaluator[database], builder[database]
        selected = db.settings.find_one({'_id': 'active_dataset_id'})['value']
        if db.forensic_research_reports.find_one({'benchmark_id': BENCHMARK}):
            print('Confirmation already consumed; report preserved.')
            return
        if db.forensic_research_benchmarks.find_one({'id': BENCHMARK}):
            raise ValueError(
                'Interrupted confirmation needs review; never regenerate a staged/frozen benchmark'
            )
        previous = json.loads((root / '.local/level4-1-locked-results.json').read_text(encoding='utf-8-sig'))
        configurations = {
            name: max(
                [
                    item
                    for item in previous['items']
                    if item['algorithm'] == name and item['feature_group'] == 'combined'
                ],
                key=lambda item: (item['validation']['f1'], item['validation']['average_precision'] or 0),
            )['configuration']
            for name in ('if', 'eif', 'dif', 'statistical')
        }
        protocol = {
            'id': BENCHMARK,
            'seed': 20261130,
            'feature_version': VERSION,
            'hypothesis': (
                'Strict prior three-day bursts versus earlier 30-day opportunity '
                'help frequency observations; invoice/approval context protects '
                'documented unusual controls.'
            ),
            'feature_names': NAMES,
            'configurations': configurations,
            'maximum_fitted_candidates': 4,
            'threshold_objective': 'validation balanced F1',
            'primary_selection': 'validation F1 then AP then fixed name tie break',
            'confirmation_use': 'once after frozen selection',
            'created_at': now(),
            'limitations': (
                'Independent generation seed and scenario groups, same '
                'construction templates; unseen-entity and unseen-template claims '
                'are not supported. Early members of a labelled future burst may '
                'be causally unobservable.'
            ),
        }
        (root / '.local/level4-2-preregistered-protocol.json').write_text(
            json.dumps(protocol, indent=2), encoding='utf-8'
        )
        source = list(
            db.ecosystem_financial_transactions.find(
                {
                    'dataset_id': selected,
                    'effective_from': {'$lte': '2016-12-31'},
                    'recorded_at': {'$lte': '2016-12-31'},
                    'amount_paise': {'$gt': 0},
                },
                {'_id': 0},
            )
            .sort('id', 1)
            .limit(1000)
        )
        records, construction_labels, manifest = construct(
            source, seed=protocol['seed'], benchmark_id=BENCHMARK
        )
        manifest.update(
            feature_version=VERSION,
            protocol_checksum=checksum(protocol),
            status='confirmation_sealed',
            base_feature_schema_checksum=manifest['feature_schema_checksum'],
            feature_schema_checksum=checksum(NAMES),
        )
        maintenance.forensic_research_records.insert_many([dict(row) for row in records])
        maintenance.forensic_research_labels.insert_many([dict(row) for row in construction_labels])
        maintenance.forensic_research_benchmarks.insert_one(dict(manifest))
        del construction_labels
        rows = features(records)
        parts = {
            split: sorted([r for r in rows if r['partition'] == split], key=lambda r: r['entity_id'])
            for split in ('train', 'validation', 'test')
        }
        development_truth = list(
            protected.forensic_research_labels.find(
                {'benchmark_id': BENCHMARK, 'split': 'validation'}, {'_id': 0}
            )
        )
        train = np.asarray(
            [
                [r['values'].get(key) if r['values'].get(key) is not None else np.nan for key in NAMES]
                for r in parts['train']
            ]
        )
        validation = np.asarray(
            [
                [r['values'].get(key) if r['values'].get(key) is not None else np.nan for key in NAMES]
                for r in parts['validation']
            ]
        )
        states: dict[str, Any] = {}
        timings = {}
        validation_outputs = channels(parts['validation'])
        for name, configuration in configurations.items():
            started = time.perf_counter()
            state = fit_detector(train, name, ResearchRun.model_validate(configuration))
            training_seconds = time.perf_counter() - started
            raw = score_detector(validation, state)
            reference = sorted(raw.tolist())
            validation_outputs[name] = normalize(raw, reference)
            artifact = checksum([BENCHMARK, name, protocol])[:32]
            artifact_checksum, size = save_artifact(
                artifact,
                {
                    'detector': state,
                    'feature_names': NAMES,
                    'feature_version': VERSION,
                    'validation_reference': reference,
                },
            )
            states[name] = {
                'state': state,
                'reference': reference,
                'artifact_id': artifact,
                'artifact_checksum': artifact_checksum,
                'artifact_bytes': size,
            }
            timings[name] = {'training_seconds': training_seconds}
        validation_outputs['ml_ensemble'] = np.mean([validation_outputs[k] for k in configurations], axis=0)
        validation_outputs['rules_plus_ml'] = np.maximum(
            validation_outputs['rules'], validation_outputs['ml_ensemble']
        )
        validation_outputs['full_hybrid'] = np.maximum.reduce(
            [
                validation_outputs['rules'],
                validation_outputs['ml_ensemble'],
                validation_outputs['temporal'],
                validation_outputs['contextual'],
            ]
        )
        selection = validation_selection(parts['validation'], development_truth, validation_outputs)
        selection.update(
            frozen_at=now(),
            protocol_checksum=checksum(protocol),
            holdout_checksum=manifest['locked_holdout']['ids_checksum'],
        )
        db.forensic_research_benchmarks.update_one(
            {'id': BENCHMARK}, {'$set': {'selection_frozen': selection, 'status': 'confirmation_opening'}}
        )
        # The confirmation labels are read only after the above immutable selection has been persisted.
        confirmation_truth = list(
            protected.forensic_research_labels.find({'benchmark_id': BENCHMARK, 'split': 'test'}, {'_id': 0})
        )
        testing = np.asarray(
            [
                [r['values'].get(key) if r['values'].get(key) is not None else np.nan for key in NAMES]
                for r in parts['test']
            ]
        )
        outputs = channels(parts['test'])
        for name, state in states.items():
            started = time.perf_counter()
            outputs[name] = normalize(score_detector(testing, state['state']), state['reference'])
            timings[name]['inference_seconds'] = time.perf_counter() - started
        outputs['ml_ensemble'] = np.mean([outputs[k] for k in configurations], axis=0)
        outputs['rules_plus_ml'] = np.maximum(outputs['rules'], outputs['ml_ensemble'])
        outputs['full_hybrid'] = np.maximum.reduce(
            [outputs['rules'], outputs['ml_ensemble'], outputs['temporal'], outputs['contextual']]
        )
        results = {
            name: evaluate_channel(parts['test'], confirmation_truth, scores, selection['thresholds'][name])
            | {'timing': timings.get(name), 'threshold': selection['thresholds'][name]}
            for name, scores in outputs.items()
        }
        report = {
            'id': BENCHMARK,
            'benchmark_id': BENCHMARK,
            'dataset_id': selected,
            'status': 'evaluated_once',
            'protocol': protocol,
            'selection': selection,
            'channels': results,
            'population': {key: len(value) for key, value in parts.items()},
            'confirmation_positive': sum(r['label'] for r in confirmation_truth),
            'promotion_decision': 'not_activated',
            'promotion_notice': (
                'Quality targets and benchmark scope are reported separately. This '
                'script cannot register or activate models; existing promotion '
                'gate remains unchanged.'
            ),
            'unsupported_channels': [
                'independently_labeled_graph',
                'historical_compliance_policy',
                'procurement_consistency_without_required_policy',
            ],
            'registered_at': now(),
        }
        db.forensic_research_reports.insert_one(dict(report))
        db.forensic_research_benchmarks.update_one({'id': BENCHMARK}, {'$set': {'status': 'evaluated_once'}})
        (root / '.local/level4-2-confirmation-report.json').write_text(
            json.dumps(report, indent=2, allow_nan=False), encoding='utf-8'
        )
        print(
            json.dumps(
                {
                    'primary': selection['primary'],
                    'primary_result': results[selection['primary']],
                    'promotion': 'not activated',
                }
            ),
            flush=True,
        )


if __name__ == '__main__':
    main()
