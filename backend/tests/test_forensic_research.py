import json

import numpy as np
import pytest
from fastapi import HTTPException
from sklearn.ensemble import IsolationForest

from app.government.forensic_features import SCHEMAS, generate
from app.government.forensic_graph import graph
from app.ml.forensic_evaluation import ensemble, evaluate
from app.ml.forensic_models import (
    export_if,
    fit_detector,
    fit_preprocessor,
    normalize,
    score_detector,
    transform,
    tree_paths,
)
from app.schemas.forensics import ResearchRun
from app.services import forensic_service as service

from .conftest import create_user, login
from .test_financial_intelligence import accounting_fixture


def fixture(db):
    accounting_fixture(db)
    db.ecosystem_financial_transactions.delete_many({})
    db.ecosystem_payments.delete_many({})
    for year in (2017, 2022, 2025):
        for day in range(1, 31):
            identity = f'T-{year}-{day:02}'
            row = {
                'id': identity,
                'dataset_id': 'one',
                'effective_from': f'{year}-01-{day:02}',
                'recorded_at': f'{year}-01-{day:02}',
                'amount_paise': 1000 + day * 10,
                'contractor_id': 'C1',
                'agency_id': 'A1',
                'project_id': 'P1',
                'invoice_id': 'INV1',
                'contract_id': 'CON1',
                'payment_id': identity + '-PAY',
                'transaction_type': 'final_expenditure',
            }
            db.ecosystem_financial_transactions.insert_one(row)
            db.ecosystem_payments.insert_one(row | {'id': identity + '-PAY', 'status': 'settled'})


@pytest.mark.parametrize('algorithm', ['if', 'eif', 'dif', 'statistical'])
def test_faithful_detectors_reproducible_json_and_score_direction(algorithm):
    rng = np.random.default_rng(4)
    training = rng.normal(0, 0.1, (100, 3))
    config = ResearchRun(n_estimators=16)
    state = fit_detector(training, algorithm, config)
    second = fit_detector(training, algorithm, config)
    probe = np.array([[0.0, 0.0, 0.0], [10.0, 10.0, 10.0]])
    scores = score_detector(probe, state)
    assert scores[1] > scores[0]
    assert np.allclose(scores, score_detector(probe, second))
    assert np.allclose(scores, score_detector(probe, json.loads(json.dumps(state))))
    assert np.allclose(scores, np.concatenate([score_detector(row[None, :], state) for row in probe]))
    if algorithm == 'eif':
        assert any(
            np.count_nonzero(node.get('normal', [])) > 1
            for tree in state['hyperplane_trees']
            for node in tree
        )
    if algorithm == 'dif':
        assert len(state['members']) == config.representations
        assert len(state['members'][0]['layers']) == 3


def test_exported_isolation_forest_matches_sklearn_scores():
    data = np.random.default_rng(2).normal(size=(50, 4))
    model = IsolationForest(n_estimators=10, max_samples=32, max_features=0.75, random_state=42).fit(data)
    assert np.allclose(-model.score_samples(data), tree_paths(data, export_if(model)))


def test_deviation_enhancement_matches_hand_computed_split_distances():
    forest = {
        'sample_size': 2,
        'trees': [
            {
                'left': [1, -1, -1],
                'right': [2, -1, -1],
                'feature': [0, -1, -1],
                'threshold': [0, -2, -2],
                'size': [2, 1, 1],
            }
        ],
    }
    scores = tree_paths(np.array([[-2.0], [1.0]]), forest, enhanced=True)
    assert np.allclose(scores, [0.5 * 2 / 1.000001, 0.5 / 1.000001])


def test_preprocessing_freezes_training_statistics_and_handles_missing():
    training = np.array([[1, np.nan, 5], [2, np.nan, 5], [3, np.nan, 5]], dtype=float)
    fitted = fit_preprocessor(training)
    assert fitted['keep'] == [0, 2] and fitted['median'] == [2, 5]
    assert fitted['constant'] == [False, True]
    assert np.isfinite(transform(np.array([[np.nan, 2000, 5]]), fitted)).all()
    assert transform(np.array([[1000.0, 0.0, 5.0]]), fitted)[0, 0] > 900
    assert fitted['median'] == [2, 5]
    with pytest.raises(ValueError):
        fit_preprocessor(np.array([[np.inf]]))


def test_evaluation_independent_confusion_and_ensemble():
    result = evaluate([0, 0, 1, 1], np.array([0.1, 0.8, 0.7, 0.9]), 0.75, 2)
    assert result['confusion_matrix'] == [[1, 1], [1, 1]]
    assert result['precision'] == result['recall'] == result['f1'] == 0.5
    assert result['false_positive_rate'] == 0.5
    assert result['precision_at_k'] == 0.5
    assert evaluate(None, np.array([0.1]), 0.5, 1)['label_status'] == 'unavailable'
    assert evaluate([0, 0], np.array([0.1, 0.2]), 0.5, 1)['roc_auc'] is None
    assert np.allclose(ensemble([np.array([0.1, 0.9]), np.array([0.3, 0.7])]), [0.2, 0.8])
    assert normalize(np.array([0.2, 0.5]), [0.1, 0.2, 0.3]).tolist() == [2 / 3, 1]


def test_features_are_point_in_time_and_exclude_same_day_and_future(db):
    fixture(db)
    config = ResearchRun(max_rows=300)
    rows = generate(db, 'one', config, lambda: None)
    row = next(row for row in rows if row['entity_id'] == 'T-2017-02')
    assert row['values']['payments_7d'] == 1
    assert row['values']['vendor_mean_ratio'] == pytest.approx(1020 / 1010)
    assert row['values']['previous_payment_days'] == 1
    assert set(row['values']) == set(SCHEMAS['transactions'])
    db.ecosystem_anomaly_ground_truth.insert_one(
        {'dataset_id': 'one', 'transaction_id': 'T-2017-02', 'label': 1}
    )
    db.ecosystem_financial_transactions.insert_one(
        {
            'dataset_id': 'one',
            'id': 'FUTURE',
            'effective_from': '2030-01-01',
            'recorded_at': '2030-01-01',
            'amount_paise': 99999999,
        }
    )
    again = generate(db, 'one', config, lambda: None)
    assert next(item for item in again if item['id'] == row['id'])['values'] == row['values']
    assert db.forensic_features.count_documents({}) == len(rows)


def test_research_job_registry_alerts_thresholds_and_reviews(client, db, tmp_path, monkeypatch):
    fixture(db)
    monkeypatch.setattr(service, 'ARTIFACTS', tmp_path)
    admin_id = create_user(db, 'forensic-admin@example.com', 'admin')
    _, admin = login(client, 'forensic-admin@example.com')
    create_user(db, 'forensic-reader@example.com', 'analyst')
    _, reader = login(client, 'forensic-reader@example.com')
    root = '/api/v1/forensics'
    body = {
        'max_rows': 90,
        'n_estimators': 8,
        'algorithms': ['if', 'eif', 'dif', 'statistical'],
        'threshold_percentile': 50,
    }
    assert client.post(root + '/jobs', json=body, headers=reader).status_code == 403
    result = client.post(root + '/jobs', json=body, headers=admin)
    assert result.status_code == 202, result.text
    job = client.get(root + '/jobs/' + result.json()['id'], headers=admin).json()
    assert job['status'] == 'completed', job
    models = client.get(root + '/models', headers=admin).json()['items']
    assert len(models) == 4
    model = models[0]
    assert model['split_counts'] == {'train': 30, 'validation': 30, 'test': 30}
    assert client.post(root + '/models/' + model['id'] + '/activate', headers=reader).status_code == 403
    assert client.post(root + '/models/' + model['id'] + '/activate', headers=admin).status_code == 409
    # Simulated qualification exercises rollback; real promotions require locked evaluation.
    for qualified in models[:2]:
        db.forensic_promotions.insert_one(
            {
                'dataset_id': 'one',
                'model_id': qualified['id'],
                'passed': True,
                'artifact_checksum': qualified['artifact_checksum'],
            }
        )
    assert client.post(root + '/models/' + model['id'] + '/activate', headers=admin).status_code == 200
    assert client.post(root + '/models/' + models[1]['id'] + '/activate', headers=admin).status_code == 200
    rollback = client.post(root + '/models/' + model['id'] + '/activate', headers=admin).json()
    assert rollback['revision'] == 3 and rollback['previous_model_id'] == models[1]['id']
    change = {
        'expected_revision': 0,
        'percentile': 50,
        'apply': False,
        'reason': 'Check review capacity using validation only',
    }
    assert (
        client.post(root + '/models/' + model['id'] + '/threshold', json=change, headers=admin).json()[
            'applied'
        ]
        is False
    )
    change['apply'] = True
    assert (
        client.post(root + '/models/' + model['id'] + '/threshold', json=change, headers=admin).status_code
        == 200
    )
    assert (
        client.post(root + '/models/' + model['id'] + '/threshold', json=change, headers=admin).status_code
        == 409
    )
    inference = client.post(root + '/models/' + model['id'] + '/inference', headers=admin)
    assert inference.status_code == 202
    listing = client.get(root + '/alerts', headers=reader).json()
    assert listing['total'] > 0
    identity = listing['items'][0]['id']
    review = {
        'expected_revision': 0,
        'status': 'under_review',
        'note': 'Checking invoice and approval evidence',
        'assignee_id': admin_id,
    }
    assert (
        client.post(root + '/alerts/' + identity + '/review', json=review, headers=reader).status_code == 403
    )
    assert (
        client.post(root + '/alerts/' + identity + '/review', json=review, headers=admin).status_code == 200
    )
    assert (
        client.post(root + '/alerts/' + identity + '/review', json=review, headers=admin).status_code == 409
    )
    client.post(root + '/models/' + model['id'] + '/inference', headers=admin)
    detail = client.get(root + '/alerts/' + identity, headers=reader).json()
    assert len(detail['reviews']) == 1 and detail['review_status'] == 'under_review'
    assert detail['observations'] and detail['source_lineage']
    assert client.get(root + '/features', headers=reader).status_code == 403
    assert client.post(root + '/models/' + model['id'] + '/evaluate', headers=reader).status_code == 403
    assert client.post(root + '/models/' + model['id'] + '/evaluate', headers=admin).status_code == 409
    path = tmp_path / (model['id'] + '.json')
    path.write_text('{}')
    with pytest.raises(HTTPException):
        service.load_artifact(model)
    db.settings.update_one({'_id': 'active_dataset_id'}, {'$set': {'value': 'other'}})
    db.ecosystem_datasets.insert_one({'id': 'other', 'status': 'ready'})
    assert client.get(root + '/alerts', headers=reader).json()['total'] == 0
    assert client.get(root + '/alerts/' + identity, headers=reader).status_code == 404


def test_graph_is_historical_and_backed_by_stored_records(db):
    accounting_fixture(db)
    db.ecosystem_ownership_relationships.insert_one(
        {
            'dataset_id': 'one',
            'id': 'OWN1',
            'contractor_id': 'C1',
            'person_id': 'PERS1',
            'effective_from': '2024-01-01',
            'recorded_at': '2024-01-01',
        }
    )
    assert graph(db, 'one', 'C1', '2023-01-01')['edges'] == []
    result = graph(db, 'one', 'C1', '2024-12-31')
    assert any(row['evidence']['id'] == 'OWN1' for row in result['edges'])
    assert len(result['components']) == 1
    assert all(row['fact_status'] == 'stored' for row in result['edges'])


@pytest.mark.parametrize(
    'grain', ['invoices', 'contracts', 'contractors', 'projects', 'agencies', 'relationships']
)
def test_separate_entity_feature_schemas_preserve_missingness(db, grain):
    accounting_fixture(db)
    db.ecosystem_projects.update_one({'id': 'P1'}, {'$set': {'recorded_at': '2020-01-01'}})
    db.ecosystem_government_organizations.insert_one(
        {
            'dataset_id': 'one',
            'id': 'A1',
            'organization_type': 'engineering_division',
            'effective_from': '2020-01-01',
            'recorded_at': '2020-01-01',
        }
    )
    rows = generate(db, 'one', ResearchRun(entity_type=grain, max_rows=30), lambda: None)
    assert rows
    assert all(set(row['values']) == set(SCHEMAS[grain]) for row in rows)
    assert all(row['known_as_of'] == row['observation_date'] for row in rows)
    assert all(
        set(row['missing_features']) == {key for key, value in row['values'].items() if value is None}
        for row in rows
    )


def test_future_settlement_is_not_available_to_historical_snapshot(db):
    fixture(db)
    db.ecosystem_payments.update_one({'id': 'T-2017-01-PAY'}, {'$set': {'recorded_at': '2025-01-01'}})
    rows = generate(db, 'one', ResearchRun(max_rows=300), lambda: None)
    assert not any(row['entity_id'] == 'T-2017-01' for row in rows)
    second = next(row for row in rows if row['entity_id'] == 'T-2017-02')
    assert second['values']['payments_7d'] == 0


def test_score_distribution_shift_has_independent_bounds():
    assert service.distribution_shift(np.array([0, 0]), np.array([1, 1])) == 1
    assert service.distribution_shift(np.array([0, 1]), np.array([0, 1])) == 0
