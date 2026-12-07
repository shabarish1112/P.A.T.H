import copy
import csv
import io
from datetime import UTC, datetime, timedelta

import pytest

from app.repositories.anomalies import AnomalyRepository

from .conftest import create_user, login
from .test_integration import seed_dataset


@pytest.fixture()
def explorer(client, db):
    create_user(db, 'explorer@example.com', 'admin')
    _, headers = login(client, 'explorer@example.com')
    seed_dataset(db)
    db.transactions.delete_many({})
    now = datetime(2026, 3, 1, tzinfo=UTC)
    for run, model in [('main', 'if'), ('extended', 'eif'), ('staging', 'eif')]:
        db.model_runs.insert_one(
            {
                'dataset_id': 'dataset-test',
                'run_id': run,
                'model': model,
                'created_at': now + timedelta(days=1 if run == 'staging' else 0),
                'top_k': 50,
                'metrics': {'rows': 200000},
            }
        )
    db.jobs.insert_one(
        {'dataset_id': 'dataset-test', 'status': 'completed', 'model_runs': {'if': 'main', 'eif': 'extended'}}
    )
    db.settings.update_one({'_id': 'active_run_id'}, {'$set': {'value': 'main'}}, upsert=True)
    for txid, amount, rank, score, risk, vendor, agency, day in [
        ('TX-A', 1002, 2, 0.81, 'High', 'Vendor South', 'Health', 2),
        ('TX-B', 200, 10, 0.9, 'Critical', 'Vendor North', 'Health', 1),
        ('TX-C', 10000, 1, 0.1, 'Low', 'Different', 'Education', 3),
    ]:
        common = {
            'dataset_id': 'dataset-test',
            'transaction_id': txid,
            'amount_paise': amount,
            'sanctioned_amount_paise': 100000,
            'date': now + timedelta(days=day - 1),
            'agency': agency,
            'vendor': vendor,
            'scheme': 'Care',
            'district': 'North',
            'payment_type': 'Electronic',
            'reversal_flag': False,
            'cancelled_flag': False,
            'contractor_id': 'CON-' + txid,
            'agency_id': 'AG-' + agency,
        }
        db.transactions.insert_one(copy.deepcopy(common))
        db.anomalies.insert_one(
            {**common, 'run_id': 'main', 'rank': rank, 'score': score, 'risk': risk, 'path_insight': {}}
        )
    alternative = db.anomalies.find_one({'transaction_id': 'TX-A'})
    alternative.pop('_id')
    db.anomalies.insert_one({**alternative, 'run_id': 'extended', 'score': 0.04, 'risk': 'Normal', 'rank': 1})
    for status, day in [('Pending Review', 0), ('Escalated', 1)]:
        db.reviews.insert_one(
            {
                'run_id': 'main',
                'transaction_id': 'TX-A',
                'status': status,
                'created_at': now + timedelta(days=day),
            }
        )
    return headers


@pytest.mark.parametrize(
    'query,expected',
    [
        ('sort=amount&order=asc', ['TX-B', 'TX-A', 'TX-C']),
        ('sort=score&order=desc', ['TX-B', 'TX-A', 'TX-C']),
        ('sort=risk&order=desc', ['TX-B', 'TX-A', 'TX-C']),
        ('sort=rank', ['TX-C', 'TX-A', 'TX-B']),
        ('sort=date', ['TX-B', 'TX-A', 'TX-C']),
        ('q=CON-TX-A', ['TX-A']),
        ('q=vendor&agency=Health&review_status=Unreviewed', ['TX-B']),
        (
            'vendor=South&agency=health&district=north&date_from=2026-03-02&date_to=2026-03-02&min_amount=10.02&max_amount=10.02&review_status=Escalated',
            ['TX-A'],
        ),
        ('q=.*', []),
        ('model=eif', ['TX-A']),
    ],
)
def test_composed_filters_and_numeric_sorting(client, explorer, query, expected):
    result = client.get('/api/anomalies?' + query, headers=explorer)
    assert result.status_code == 200, result.text
    assert [r['transaction_id'] for r in result.json()['items']] == expected
    assert result.json()['total'] == len(expected)


@pytest.mark.parametrize(
    'query',
    [
        'date_from=2026-03-03&date_to=2026-01-01',
        'min_amount=2&max_amount=1',
        'min_amount=0.001',
        'sort=vendor',
        'order=sideways',
        'offset=5000',
        'limit=0',
        '$where=evil',
    ],
)
def test_invalid_filters_fail_validation(client, explorer, query):
    assert client.get('/api/anomalies?' + query, headers=explorer).status_code == 422


def test_pagination_export_and_duplicate_suppression(client, db, explorer):
    duplicate = db.anomalies.find_one({'run_id': 'main', 'transaction_id': 'TX-A'})
    duplicate.pop('_id')
    db.anomalies.insert_one(duplicate)
    result = client.get('/api/anomalies?sort=amount&limit=1&offset=1', headers=explorer).json()
    assert result['total'] == 3 and result['items'][0]['transaction_id'] == 'TX-A'
    assert result['duplicate_alerts_suppressed'] == 1
    assert result['items'][0]['rank_percentile'] == 99.9995
    assert result['selected_run_id'] == 'main' and result['selected_model_label'] == 'IF'
    assert {r['run_id'] for r in result['available_runs']} == {'main', 'extended'}
    assert AnomalyRepository(db).count_for_run('main') == 3
    assert AnomalyRepository(db).sum_flagged_volume('main') == 11202
    db.anomalies.update_many({'transaction_id': 'TX-A'}, {'$set': {'vendor': '=1+1'}})
    response = client.get('/api/anomalies/export?agency=Health&limit=1&offset=1', headers=explorer)
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert response.headers['cache-control'] == 'private, no-store'
    assert len(rows) == 2 and any(r['vendor'] == "'=1+1" for r in rows)


def test_selected_model_is_used_for_detail_and_review(client, db, explorer):
    detail = client.get('/api/transactions/TX-A?run_id=extended', headers=explorer)
    assert detail.status_code == 200, detail.text
    assert detail.json()['anomaly_score'] == 0.04 and detail.json()['run_id'] == 'extended'
    result = client.put(
        '/api/reviews/TX-A?run_id=extended',
        headers=explorer,
        json={'status': 'False Alert', 'note': 'Source records explain this selected model observation.'},
    )
    assert result.status_code == 200 and result.json()['run_id'] == 'extended'
    assert db.reviews.find_one({'run_id': 'extended'})['status'] == 'False Alert'
    assert (
        client.get('/api/anomalies?run_id=main&review_status=Escalated', headers=explorer).json()['total']
        == 1
    )


def test_unpublished_and_foreign_versions_are_not_visible(client, db, explorer):
    db.model_runs.insert_one({'run_id': 'foreign', 'dataset_id': 'different', 'model': 'if'})
    for run in ('staging', 'foreign', 'missing'):
        assert client.get('/api/anomalies?run_id=' + run, headers=explorer).status_code == 404
        assert client.get('/api/transactions/TX-A?run_id=' + run, headers=explorer).status_code == 404
        assert (
            client.put(
                '/api/reviews/TX-A?run_id=' + run,
                headers=explorer,
                json={'status': 'False Alert', 'note': 'This must not affect another dataset.'},
            ).status_code
            == 404
        )
    assert client.get('/api/anomalies?run_id=extended&model=if', headers=explorer).status_code == 422
    assert client.get('/api/anomalies/export').status_code == 401


def test_yield_uses_latest_decision_per_payment(db):
    from app.repositories.reviews import ReviewRepository

    repository = ReviewRepository(db)
    assert repository.investigation_yield('r') is None
    for tx, status in [('a', 'Confirmed Finding'), ('b', 'Confirmed Finding'), ('a', 'False Positive')]:
        repository.create({'run_id': 'r', 'transaction_id': tx, 'status': status})
    repository.create({'run_id': 'other', 'transaction_id': 'c', 'status': 'Confirmed Finding'})
    assert repository.investigation_yield('r') == 0.5


def test_breakdown_suppresses_duplicate_payments(client, db, explorer):
    duplicate = db.anomalies.find_one({'run_id': 'main', 'transaction_id': 'TX-A'})
    duplicate.pop('_id')
    db.anomalies.insert_one(duplicate)
    rows = AnomalyRepository(db).breakdown('main', 'agency')
    assert sum(row['count'] for row in rows) == 3


def test_previous_run_uses_same_dataset_model_and_only_published_versions(db):
    from app.repositories.models import ModelRepository

    now = datetime(2026, 3, 10, tzinfo=UTC)
    for run, model, dataset, days in [
        ('current', 'if', 'one', 0),
        ('correct', 'if', 'one', 4),
        ('other-model', 'eif', 'one', 1),
        ('other-data', 'if', 'two', 2),
        ('staging', 'if', 'one', 3),
    ]:
        db.model_runs.insert_one(
            {'run_id': run, 'model': model, 'dataset_id': dataset, 'created_at': now - timedelta(days=days)}
        )
    db.jobs.insert_one({'dataset_id': 'one', 'status': 'completed', 'run_id': 'correct'})
    assert ModelRepository(db).previous_run('current')['run_id'] == 'correct'


def test_latest_review_ties_use_newest_event_id(db):
    from app.repositories.reviews import ReviewRepository

    moment = datetime(2026, 1, 1, tzinfo=UTC)
    for status in ['Escalated', 'False Alert']:
        db.reviews.insert_one({'run_id': 'r', 'transaction_id': 'T', 'status': status, 'created_at': moment})
    assert ReviewRepository(db).latest('r', 'T')['status'] == 'False Alert'


def test_dashboard_reuses_immutable_cash_generation_without_rescanning(db, monkeypatch):
    from app.core.cache import MemoryCache
    from app.core.config import get_settings
    from app.government.finance import FinancialIntelligence
    from app.repositories.models import ModelRepository
    from app.repositories.reviews import ReviewRepository
    from app.repositories.settings import SettingsRepository
    from app.repositories.transactions import TransactionRepository
    from app.services.analytics_service import AnalyticsService

    seed_dataset(db)
    db.ecosystem_datasets.insert_one({'id': 'dataset-test', 'status': 'ready'})
    db.intelligence_read_models.insert_one({'dataset_id': 'dataset-test', 'status': 'ready', 'build_id': 'a'})
    calls = []

    def expenditure(self):
        calls.append(self.materialization['build_id'])
        return {'net_disbursements_paise': 29 if self.materialization['build_id'] == 'a' else 31}

    monkeypatch.setattr(FinancialIntelligence, 'expenditure', expenditure)
    cache = MemoryCache()
    service = AnalyticsService(
        AnomalyRepository(db),
        ModelRepository(db),
        ReviewRepository(db),
        SettingsRepository(db),
        TransactionRepository(db),
        cache,
        get_settings(),
    )
    assert service.summary().total_disbursed_paise.value == 29
    cache.invalidate('analytics:')
    assert service.summary().total_disbursed_paise.value == 29
    assert calls == ['a']
    db.intelligence_read_models.update_one({}, {'$set': {'build_id': 'b'}})
    assert service.summary().total_disbursed_paise.value == 31
    assert calls == ['a', 'b']


def test_dataset_reselection_restores_published_model_not_foreign_or_staged(db):
    from app.government.active import activate
    from app.repositories.settings import SettingsRepository

    for identity in ['one', 'two']:
        db.datasets.insert_one({'dataset_id': identity, 'status': 'ready'})
    now = datetime(2026, 1, 1, tzinfo=UTC)
    for run, model, day in [('complete', 'if', 0), ('alternative', 'eif', 1), ('staging', 'if', 2)]:
        db.model_runs.insert_one(
            {'dataset_id': 'one', 'run_id': run, 'model': model, 'created_at': now + timedelta(days=day)}
        )
    db.jobs.insert_one(
        {'dataset_id': 'one', 'status': 'completed', 'model_runs': {'if': 'complete', 'eif': 'alternative'}}
    )
    db.settings.insert_one({'_id': 'active_run_id', 'value': 'foreign'})
    assert activate(db, 'one')['active_run_id'] == 'complete'
    assert SettingsRepository(db).active_run_id() == 'complete'
    db.settings.update_one({'_id': 'active_run_id'}, {'$set': {'value': 'alternative'}})
    assert activate(db, 'one')['active_run_id'] == 'alternative'
    assert activate(db, 'two')['active_run_id'] is None
    assert SettingsRepository(db).active_run_id() is None
