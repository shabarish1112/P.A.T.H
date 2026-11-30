from __future__ import annotations

import csv
import json

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from app.ml.supervised import FEATURES, features, predict, probabilities, read_csv, train
from scripts.generate_synthetic_pack import generate_pack

from .conftest import create_user, login


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def pack(tmp_path):
    output = tmp_path / 'pack'
    generate_pack(output, transactions=1000, vendors=50, agencies=50)
    return output


def test_roundtrip_and_sklearn_prediction_parity(pack, tmp_path):
    output = tmp_path / 'model'
    report = train(pack, output)
    artifact = json.loads((output / 'model.json').read_text())
    assert report['splits']['test']['records'] > 100
    assert read_csv(output / 'test_predictions.csv')
    rows = read_csv(pack / 'transactions.csv')
    splits = {row['transaction_id']: row['split'] for row in read_csv(pack / 'temporal_splits.csv')}
    labels = {
        row['transaction_id']: row['is_simulated_fraud'] for row in read_csv(pack / 'transaction_labels.csv')
    }
    mask = np.array([splits[row['transaction_id']] == 'train' for row in rows])
    y = np.array([int(labels[row['transaction_id']] == 'true') for row in rows])
    matrix = features(rows)
    scaler = StandardScaler().fit(matrix[mask])
    model = LogisticRegression(class_weight='balanced', max_iter=2000, random_state=42)
    model.fit(scaler.transform(matrix[mask]), y[mask])
    np.testing.assert_allclose(
        probabilities(matrix, artifact), model.predict_proba(scaler.transform(matrix))[:, 1]
    )
    predictions = tmp_path / 'predictions.csv'
    assert predict(output / 'model.json', pack / 'transactions.csv', predictions) == 1000
    assert len(read_csv(predictions)) == 1000
    with pytest.raises(ValueError, match='already exists'):
        train(pack, output)
    with pytest.raises(ValueError, match='already exists'):
        predict(output / 'model.json', pack / 'transactions.csv', predictions)


def test_future_and_same_day_records_cannot_change_earlier_features(pack):
    rows = read_csv(pack / 'transactions.csv')
    matrix = features(rows)
    first_day = rows[0]['date']
    first = [row for row in rows if row['date'] == first_day]
    np.testing.assert_array_equal(features(first), matrix[: len(first)])
    changed = [dict(row) for row in rows]
    for row in changed[len(first) :]:
        row['amount'] = '999999999'
    np.testing.assert_array_equal(features(changed)[: len(first)], matrix[: len(first)])
    reversed_features = features(list(reversed(rows)))
    np.testing.assert_array_equal(reversed_features[::-1], matrix)


def test_targets_ids_and_outcome_flags_are_not_features(pack):
    rows = read_csv(pack / 'transactions.csv')
    changed = [
        {
            **row,
            'transaction_id': f'new-{i}',
            'injected_anomaly': 'true',
            'cancelled_flag': 'true',
            'scenario': 'fraud',
            'payment_status': 'cancelled',
            'vendor_id': 'altered',
            'is_simulated_fraud': 'true',
        }
        for i, row in enumerate(rows)
    ]
    np.testing.assert_array_equal(features(rows), features(changed))
    assert len(FEATURES) == 10


def test_reject_bad_features_and_artifact(pack):
    rows = read_csv(pack / 'transactions.csv')[:2]
    with pytest.raises(ValueError, match='unique'):
        features([rows[0], rows[0]])
    with pytest.raises(ValueError, match='finite'):
        features([{**rows[0], 'amount': 'nan'}])
    with pytest.raises(ValueError, match='Required'):
        features([{'amount': '12'}])
    with pytest.raises(ValueError, match='Unsupported'):
        probabilities(features(rows), {'version': 7})


def test_reject_missing_labels_and_overlapping_splits(pack, tmp_path):
    path = pack / 'transaction_labels.csv'
    original = read_csv(path)
    write_csv(path, original[:-1])
    with pytest.raises(ValueError, match='match every'):
        train(pack, tmp_path / 'bad')
    write_csv(path, original)
    path = pack / 'temporal_splits.csv'
    rows = read_csv(path)
    rows[0]['split'] = 'test'
    write_csv(path, rows)
    with pytest.raises(ValueError, match='chronological'):
        train(pack, tmp_path / 'bad')


def test_score_with_strictly_prior_history(pack, tmp_path):
    output = tmp_path / 'model'
    train(pack, output)
    rows = read_csv(pack / 'transactions.csv')
    prior = [row for row in rows if row['date'] < '2025-04-01']
    later = [row for row in rows if row['date'] >= '2025-04-01']
    history, payments = tmp_path / 'history.csv', tmp_path / 'later.csv'
    write_csv(history, prior)
    write_csv(payments, later)
    assert predict(output / 'model.json', payments, tmp_path / 'out.csv', history) == len(later)
    with pytest.raises(ValueError, match='strictly before'):
        predict(output / 'model.json', payments, tmp_path / 'bad.csv', payments)


def test_evaluation_requires_auth_and_handles_missing_or_broken_artifact(client, db, tmp_path, monkeypatch):
    from app.routes import supervised

    path = tmp_path / 'evaluation.json'
    monkeypatch.setattr(supervised, 'REPORT_PATH', path)
    assert client.get('/api/models/supervised/evaluation').status_code == 401
    create_user(db, 'classifier@example.com', 'analyst')
    _, headers = login(client, 'classifier@example.com')
    response = client.get('/api/models/supervised/evaluation', headers=headers)
    assert response.json()['available'] is False
    assert response.headers['cache-control'] == 'private, no-store'
    path.write_text('{broken', encoding='utf-8')
    assert client.get('/api/models/supervised/evaluation', headers=headers).status_code == 503
    path.write_text(
        json.dumps(
            {'splits': {'test': {'records': 100}}, 'threshold': 0.7, 'limitations': ['Synthetic only']}
        ),
        encoding='utf-8',
    )
    assert client.get('/api/models/supervised/evaluation', headers=headers).json()['test']['records'] == 100


def test_cancellation_feature_requires_a_positive_payment_and_strictly_earlier_date(pack):
    row = read_csv(pack / 'transactions.csv')[0]
    row = {**row, 'date': '2025-02-02', 'amount': '100'}
    for day, amount, expected in [
        ('2025-02-01', '100', 1),
        ('2025-02-02', '100', 0),
        ('2025-02-03', '100', 0),
        ('2025-02-01', '0', 0),
        ('', '100', 0),
    ]:
        assert features([{**row, 'cancelled_on': day, 'amount': amount}])[0, -1] == expected
