from __future__ import annotations

import json

import pytest

from app.core.config import get_settings
from app.services import assistant_service

from .conftest import create_user, login
from .test_insights import seed_run
from .test_integration import seed_dataset


@pytest.fixture
def reader(client, db):
    seed_dataset(db)
    seed_run(db)
    create_user(db, 'profiles@example.com', 'analyst')
    _, headers = login(client, 'profiles@example.com')
    return headers


def test_profiles_require_auth_and_validate_kind(client):
    assert client.get('/api/profiles/vendors').status_code == 401
    assert client.post('/api/assistant/explain', json={}).status_code == 401


def test_profiles_aggregate_and_link_real_records(client, db, reader):
    result = client.get('/api/profiles/vendors', headers=reader)
    assert result.status_code == 200
    assert result.headers['cache-control'] == 'private, no-store'
    assert result.json()['items'][0]['transaction_count'] == 2
    assert result.json()['items'][0]['total_paise'] == 20001
    detail = client.get('/api/profiles/vendors/detail?name=V', headers=reader).json()
    assert detail['selected_alerts'] == 1
    assert detail['selected_alert_rate'] == 50
    assert detail['critical_alerts'] == 1
    assert len(detail['history']) == 1
    assert detail['history'][0]['total_paise'] == 20001
    assert detail['recent_payments'][0]['transaction_id'] == 'TX-2'
    assert detail['alerts'][0]['transaction_id'] == 'TX-1'
    agency = client.get('/api/profiles/agencies/detail?name=A', headers=reader).json()
    assert agency['summary']['total_paise'] == 20001
    assert agency['entity_id'] != detail['entity_id']
    assert client.get('/api/profiles/other', headers=reader).status_code == 422
    assert client.get('/api/profiles/vendors/detail?name=unknown', headers=reader).status_code == 404
    assert client.get('/api/profiles/vendors?q=.*', headers=reader).json()['items'] == []


def test_profile_pagination_and_dataset_run_isolation(client, db, reader):
    row = db.transactions.find_one({'transaction_id': 'TX-1'})
    row.pop('_id')
    db.transactions.insert_one({**row, 'transaction_id': 'TX-3', 'vendor': 'Z'})
    first = client.get('/api/profiles/vendors?limit=1', headers=reader).json()
    assert first['next_cursor'] == 'V'
    second = client.get('/api/profiles/vendors?limit=1&cursor=V', headers=reader).json()
    assert second['items'][0]['name'] == 'Z'
    assert second['next_cursor'] is None
    db.settings.update_one({'_id': 'active_dataset_id'}, {'$set': {'value': 'new'}})
    assert client.get('/api/profiles/vendors', headers=reader).json()['items'] == []
    db.transactions.insert_one({**row, 'dataset_id': 'new'})
    detail = client.get('/api/profiles/vendors/detail?name=V', headers=reader).json()
    assert detail['selected_alert_rate'] is None
    assert detail['selected_alerts'] == 0
    assert detail['run_id'] is None


def test_assistant_offline_facts_and_no_mutations(client, db, reader):
    for scope, name in [('vendors', 'V'), ('agencies', 'A'), ('transaction', 'TX-2')]:
        response = client.post(
            '/api/assistant/explain',
            headers=reader,
            json={
                'scope': scope,
                'name': name,
                'dataset_id': 'dataset-test',
                'focus': 'history',
            },
        )
        assert response.status_code == 200
        answer = response.json()
        assert answer['mode'] == 'deterministic'
        assert answer['facts']
        assert answer['checks']
        assert response.headers['cache-control'] == 'private, no-store'
    assert db.anomalies.count_documents({}) == 1
    assert db.reviews.count_documents({}) == 0
    assert (
        client.post(
            '/api/assistant/explain',
            headers=reader,
            json={
                'scope': 'vendors',
                'name': 'V',
                'dataset_id': 'old',
            },
        ).status_code
        == 409
    )


def test_assistant_missing_dataset_and_subject(client, db, reader):
    assert (
        client.post(
            '/api/assistant/explain',
            headers=reader,
            json={
                'scope': 'vendors',
                'name': 'unknown',
                'dataset_id': 'dataset-test',
            },
        ).status_code
        == 404
    )
    db.settings.delete_many({})
    assert client.get('/api/profiles/agencies', headers=reader).json()['dataset_id'] is None
    assert client.get('/api/profiles/agencies/detail?name=A', headers=reader).status_code == 404


@pytest.mark.parametrize(
    'content',
    [
        {'evidence_ids': ['alerts'], 'check_ids': ['documents']},
        {'evidence_ids': ['invented'], 'check_ids': ['documents']},
        {'evidence_ids': ['alerts'], 'check_ids': ['invented']},
        {'evidence_ids': ['alerts'], 'check_ids': [], 'claim': 'unsupported'},
        'not valid json',
        '__large__',
        '__http_error__',
    ],
)
def test_ollama_transport_selects_only_verified_references(client, reader, monkeypatch, content):
    monkeypatch.setenv('OLLAMA_ENABLED', 'true')
    monkeypatch.setenv('OLLAMA_MODEL', 'local-test')
    get_settings.cache_clear()
    calls = []

    class Response:
        status = 503 if content == '__http_error__' else 200

        def read(self, limit):
            if content == '__large__':
                return b'x' * limit
            return json.dumps({'message': {'content': json.dumps(content)}}).encode()

    class Connection:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, method, path, body, headers):
            calls.append(json.loads(body))
            assert path == '/api/chat'

        def getresponse(self):
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(assistant_service.http.client, 'HTTPConnection', Connection)
    response = client.post(
        '/api/assistant/explain',
        headers=reader,
        json={
            'scope': 'vendors',
            'name': 'V',
            'dataset_id': 'dataset-test',
            'focus': 'checks',
        },
    ).json()
    valid = (
        isinstance(content, dict)
        and content.get('evidence_ids') == ['alerts']
        and content.get('check_ids') == ['documents']
    )
    assert response['mode'] == ('ollama' if valid else 'deterministic')
    assert 'unsupported' not in ' '.join(fact['text'] for fact in response['facts'])
    assert calls[0]['stream'] is False
    assert calls[0]['format']['additionalProperties'] is False


def test_ollama_timeout_and_analysis_change_fallback(client, db, reader, monkeypatch):
    monkeypatch.setenv('OLLAMA_ENABLED', 'true')
    monkeypatch.setenv('OLLAMA_MODEL', 'local-test')
    get_settings.cache_clear()

    def unavailable(*args):
        raise TimeoutError()

    monkeypatch.setattr(assistant_service, 'ask_ollama', unavailable)
    body = {'scope': 'vendors', 'name': 'V', 'dataset_id': 'dataset-test'}
    assert client.post('/api/assistant/explain', headers=reader, json=body).json()['mode'] == 'deterministic'

    def changed(*args):
        db.settings.update_one({'_id': 'active_dataset_id'}, {'$set': {'value': 'new'}})
        raise TimeoutError()

    monkeypatch.setattr(assistant_service, 'ask_ollama', changed)
    assert client.post('/api/assistant/explain', headers=reader, json=body).status_code == 409


def test_singular_payment_help_and_busy_fallback(client, db, reader, monkeypatch):
    db.transactions.delete_one({'transaction_id': 'TX-2'})
    body = {'scope': 'vendors', 'name': 'V', 'dataset_id': 'dataset-test'}
    answer = client.post('/api/assistant/explain', headers=reader, json=body).json()
    text = ' '.join(fact['text'] for fact in answer['facts'])
    assert '1 payment,' in text
    assert '1 payments' not in text
    monkeypatch.setenv('OLLAMA_ENABLED', 'true')
    monkeypatch.setenv('OLLAMA_MODEL', 'local-test')
    get_settings.cache_clear()
    assistant_service._capacity.acquire()
    assistant_service._capacity.acquire()
    try:
        answer = client.post('/api/assistant/explain', headers=reader, json=body).json()
        assert answer['mode'] == 'deterministic'
        assert 'busy' in answer['notice']
    finally:
        assistant_service._capacity.release()
        assistant_service._capacity.release()
