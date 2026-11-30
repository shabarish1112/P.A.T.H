from collections import Counter

import numpy as np
import pytest
from pydantic import ValidationError

from app.government.research_benchmark import FEATURES, construct, extract
from app.government.research_diagnostics import feature_quality
from app.ml.forensic_evaluation import evaluate
from app.ml.forensic_models import normalize
from app.ml.research_methods import capacity_metrics, promotion_gate, select_threshold, wilson
from app.schemas.research import ExperimentRequest
from app.services import forensic_service, research_service
from app.services.forensic_service import digest

from .conftest import create_user, login


@pytest.fixture(scope='module')
def controlled():
    source = [
        {
            'id': f'SRC-{index}',
            'dataset_id': 'one',
            'amount_paise': 10000 + index * 100,
            'contractor_id': f'C-{index % 20}',
            'agency_id': f'A-{index % 5}',
            'project_id': f'P-{index % 10}',
        }
        for index in range(100)
    ]
    return construct(source)


def test_controlled_benchmark_is_diverse_group_isolated_and_locked(controlled):
    records, labels, manifest = controlled
    assert len({row['id'] for row in records}) == len(records) == len(labels)
    assert digest(sorted(records, key=lambda row: row['id'])) == manifest['records_checksum']
    groups = [
        {row['group_id'] for row in records if row['split'] == split}
        for split in ('train', 'validation', 'test')
    ]
    assert not groups[0] & groups[1] and not groups[1] & groups[2] and not groups[0] & groups[2]
    test_positive = [row for row in labels if row['split'] == 'test' and row['label'] == 1]
    assert len(test_positive) >= 200
    assert len(Counter(row['category'] for row in test_positive)) == 9
    assert len({row['group_id'] for row in test_positive}) >= 200
    assert any(row['category'] == 'documented_unusual' and row['label'] == 0 for row in labels)
    assert all('label' not in row and 'category' not in row for row in records)


def test_research_features_have_no_labels_and_exclude_same_day(controlled):
    records, _, _ = controlled
    rows = extract(records[:100])
    assert all(set(row['values']) == set(FEATURES) for row in rows)
    assert all('group_id' not in row['values'] and 'partition' not in row['values'] for row in rows)
    first = min(rows, key=lambda row: row['observation_date'])
    assert first['values']['payments_7d'] == 0
    clone = dict(records[0]) | {'recorded_at': '2030-01-01'}
    with pytest.raises(ValueError):
        extract([clone])


@pytest.mark.parametrize('scores', [np.array([np.nan]), np.array([np.inf]), np.array([])])
def test_invalid_scores_cannot_silently_become_normal(scores):
    with pytest.raises(ValueError):
        evaluate(None, scores, 0.5, 1)
    with pytest.raises(ValueError):
        normalize(scores, [0.1, 0.2])


def test_threshold_boundaries_capacity_and_confusion_are_exact():
    truth = [0, 0, 1, 1]
    scores = np.array([0.1, 0.5, 0.5, 0.9])
    result = capacity_metrics(truth, scores, 0.5, 1)
    assert result['confusion_matrix'] == [[2, 0], [1, 1]]
    assert result['precision'] == 1 and result['recall'] == 0.5
    assert result['estimated_review_days'] == 1
    chosen = select_threshold(truth, scores, 'balanced', 1)
    assert chosen['selection_scope'] == 'validation only'
    assert chosen['f1'] >= result['f1']
    assert wilson(0, 0) is None and wilson(10, 10)[0] > 0.7
    with pytest.raises(ValueError):
        evaluate([1], np.array([0.1, 0.2]), 0.5, 1)


def test_quality_gate_fails_closed_on_thin_or_poor_evidence():
    metrics = {
        'recall': 0.8,
        'precision': 0.8,
        'f1': 0.8,
        'average_precision': 0.9,
        'prevalence': 0.05,
        'positives': 250,
        'false_positive_rate': 0.02,
    }
    assert promotion_gate(metrics, 3, 150)['passed']
    assert not promotion_gate(metrics | {'positives': 5}, 3, 150)['passed']
    assert not promotion_gate(metrics | {'recall': 0}, 3, 150)['passed']
    assert not promotion_gate(metrics, 1, 150)['passed']
    assert not promotion_gate(metrics, 3, 5)['passed']


def test_feature_quality_detects_missing_constant_and_redundant_columns():
    rows = [{'values': {'a': value, 'b': value * 2, 'missing': None, 'constant': 1}} for value in range(5)]
    quality = feature_quality(rows, ['a', 'b', 'missing', 'constant'])
    assert quality['features']['missing']['missing_fraction'] == 1
    assert quality['features']['constant']['constant']
    assert quality['high_correlations'][0]['correlation'] == pytest.approx(1)


def test_experiment_requests_validate_unique_seeds():
    with pytest.raises(ValidationError):
        ExperimentRequest(seeds=[42, 42])
    with pytest.raises(ValidationError):
        ExperimentRequest(seeds=[-1])


def test_locked_research_job_reads_test_labels_only_after_selection(
    client, db, controlled, monkeypatch, tmp_path
):
    records, labels, original_manifest = controlled
    selected_groups = set()
    for split in ('train', 'validation', 'test'):
        selected_groups.update(
            row['group_id']
            for row in labels
            if row['split'] == split and row['label'] == 0 and row['category'] == 'constructed_consistent'
        )
    # Small deterministic integration fixture retains every category, without asserting detection success.
    keep_ids = set()
    for split in ('train', 'validation', 'test'):
        keep_ids.update(
            row['entity_id'] for row in [r for r in labels if r['split'] == split and r['label'] == 0][:40]
        )
        for category in {row['category'] for row in labels if row['label']}:
            groups = sorted(
                {row['group_id'] for row in labels if row['split'] == split and row['category'] == category}
            )[:2]
            keep_ids.update(row['entity_id'] for row in labels if row['group_id'] in groups)
    records = [row for row in records if row['id'] in keep_ids]
    labels = [row for row in labels if row['entity_id'] in keep_ids]
    manifest = original_manifest | {
        'records_checksum': digest(sorted(records, key=lambda row: row['id'])),
        'label_checksum': digest(sorted(labels, key=lambda row: row['entity_id'])),
        'locked_holdout': {
            'ids_checksum': digest(sorted(row['id'] for row in records if row['split'] == 'test'))
        },
    }
    db.settings.insert_one({'_id': 'active_dataset_id', 'value': 'one'})
    db.ecosystem_datasets.insert_one({'id': 'one', 'status': 'ready'})
    db.forensic_research_benchmarks.insert_one(dict(manifest))
    db.forensic_research_records.insert_many([dict(row) for row in records])
    monkeypatch.setattr(forensic_service, 'ARTIFACTS', tmp_path)
    accessed = []
    failed_once = False

    def protected(identity, splits):
        nonlocal failed_once
        if splits == ['test']:
            assert db.forensic_research_benchmarks.find_one({'id': identity})['selection_frozen']
            if not failed_once:
                failed_once = True
                raise RuntimeError('Injected infrastructure failure before reading held-out labels')
        accessed.append(splits)
        return [row for row in labels if row['split'] in splits]

    monkeypatch.setattr(research_service, 'protected_labels', protected)
    create_user(db, 'research-admin@example.com', 'admin')
    _, admin = login(client, 'research-admin@example.com')
    create_user(db, 'research-reader@example.com', 'analyst')
    _, reader = login(client, 'research-reader@example.com')
    root = '/api/v1/research'
    assert client.get(root + '/status', headers=reader).status_code == 403
    response = client.post(root + '/experiments', json={'seeds': [42]}, headers=admin)
    assert response.status_code == 202, response.text
    status = client.get(root + '/status', headers=admin).json()
    assert status['jobs'][0]['status'] == 'failed'
    assert client.post(root + '/experiments', json={'seeds': [77]}, headers=admin).status_code == 409
    resumed = client.post(root + '/experiments', json={'seeds': [42]}, headers=admin)
    assert resumed.status_code == 202
    status = client.get(root + '/status', headers=admin).json()
    assert status['jobs'][0]['status'] == 'completed', status['jobs']
    assert accessed == [['train', 'validation'], ['train', 'validation'], ['test']]
    assert client.post(root + '/experiments', json={'seeds': [42]}, headers=admin).status_code == 409
    experiments = client.get(root + '/experiments', headers=admin).json()
    assert len(experiments['items']) == 11
    report = experiments['report']
    assert not report['primary_result']['promotion_gate']['passed']
    candidate = experiments['items'][0]
    simulator = client.post(
        root + '/capacity',
        json={'candidate_id': candidate['id'], 'threshold': 0.5, 'daily_capacity': 10},
        headers=admin,
    )
    assert simulator.status_code == 200 and simulator.json()['scope'] == 'validation only'
    assert (
        client.post(
            root + '/capacity', json={'candidate_id': candidate['id'], 'threshold': 0.5}, headers=reader
        ).status_code
        == 403
    )
