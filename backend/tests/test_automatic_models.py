from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

from app.core.config import get_settings
from app.repositories.models import ModelRepository
from app.repositories.settings import SettingsRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.auth import AuthUser
from app.schemas.enums import ModelName, Role
from app.services import model_service
from app.services.model_service import ModelService

from .conftest import create_user, login
from .test_integration import seed_dataset


def service(db):
    return ModelService(
        ModelRepository(db), TransactionRepository(db), SettingsRepository(db), MagicMock(), get_settings()
    )


def actor():
    return AuthUser(id='test', email='automatic@example.com', role=Role.admin, is_active=True)


def test_csv_upload_automatically_runs_all_models_and_activates_if(client, db):
    create_user(db, 'auto-admin@example.com', 'admin')
    _, headers = login(client, 'auto-admin@example.com')
    content = 'transaction_id,date,agency,scheme,vendor,district,amount,sanctioned_amount\n'
    content += '\n'.join(
        f'AUTO-{i},2026-01-0{i},Agency,Scheme,Vendor,District,{i * 100},100000' for i in range(1, 5)
    )
    result = client.post(
        '/api/datasets/upload', headers=headers, files={'file': ('auto.csv', content, 'text/csv')}
    )
    assert result.status_code == 201, result.text
    job_id = result.json()['analysis_job']['job_id']
    job = client.get(f'/api/models/jobs/{job_id}', headers=headers).json()
    assert job['status'] == 'completed', job
    assert job['automatic'] is True
    assert set(job['model_runs']) == {'if', 'eif', 'dif'}
    assert len(set(job['model_runs'].values())) == 3
    assert db.model_runs.count_documents({'dataset_id': result.json()['dataset_id']}) == 3
    assert SettingsRepository(db).active_run_id() == job['model_runs']['if']
    assert client.get('/api/models/automatic', headers=headers).json()['job_id'] == job_id
    assert db.locks.count_documents({}) == 0
    # Duplicate worker delivery is harmless once completed.
    service(db).execute_automatic(job_id, actor())
    assert db.model_runs.count_documents({}) == 3


def test_auto_failure_rolls_back_partial_models_and_preserves_previous_pointer(db, monkeypatch):
    seed_dataset(db)
    svc = service(db)
    svc.settings_repo.set('active_run_id', 'previous')
    original = model_service.run_model

    def fail_second(matrix, model, *args, **kwargs):
        if model == ModelName.extended_isolation_forest:
            raise RuntimeError('test model failure')
        return original(matrix, model, *args, **kwargs)

    monkeypatch.setattr(model_service, 'run_model', fail_second)
    job = svc.queue_automatic('dataset-test', actor())
    svc.execute_automatic(job.job_id, actor())
    assert svc.get_job(job.job_id).status == 'failed'
    assert svc.get_job(job.job_id).model_runs == {}
    assert db.model_runs.count_documents({}) == 0
    assert db.anomalies.count_documents({}) == 0
    assert svc.settings_repo.get('active_run_id') == 'previous'
    assert db.locks.count_documents({}) == 0


def test_auto_waits_for_lease_and_deduplicates_queued_job(db, monkeypatch):
    seed_dataset(db)
    svc = service(db)
    job = svc.queue_automatic('dataset-test', actor())
    assert svc.queue_automatic('dataset-test', actor()).job_id == job.job_id
    original = svc.models.acquire_lock
    attempts = []

    def delayed_lock(owner, seconds):
        attempts.append(owner)
        return original(owner, seconds) if len(attempts) > 1 else False

    monkeypatch.setattr(svc.models, 'acquire_lock', delayed_lock)
    monkeypatch.setattr(model_service.time, 'sleep', lambda seconds: None)
    svc.execute_automatic(job.job_id, actor())
    assert len(attempts) == 2
    assert svc.get_job(job.job_id).status == 'completed'


def test_new_upload_supersedes_waiting_analysis_without_scoring_wrong_data(db):
    seed_dataset(db)
    svc = service(db)
    job = svc.queue_automatic('dataset-test', actor())
    svc.settings_repo.set('active_dataset_id', 'newer-dataset')
    svc.execute_automatic(job.job_id, actor())
    assert svc.get_job(job.job_id).status == 'failed'
    assert db.model_runs.count_documents({}) == 0
    assert svc.latest_automatic() is None


def test_automatic_endpoints_require_auth_and_a_dataset(client, db):
    assert client.get('/api/models/automatic').status_code == 401
    assert client.post('/api/models/automatic').status_code == 401
    create_user(db, 'retry@example.com', 'analyst')
    _, headers = login(client, 'retry@example.com')
    assert client.get('/api/models/automatic', headers=headers).json() is None
    assert client.post('/api/models/automatic', headers=headers).status_code == 409
    seed_dataset(db)
    response = client.post('/api/models/automatic', headers=headers)
    assert response.status_code == 202
    job = client.get('/api/models/automatic', headers=headers).json()
    assert job['status'] == 'completed'
    assert set(job['model_runs']) == {'if', 'eif', 'dif'}


def test_stale_status_enables_retry_instead_of_polling_forever(db):
    seed_dataset(db)
    svc = service(db)
    job = svc.queue_automatic('dataset-test', actor())
    db.jobs.update_one(
        {'job_id': job.job_id},
        {'$set': {'status': 'running', 'updated_at': datetime.now(UTC) - timedelta(hours=1)}},
    )
    assert svc.latest_automatic().status == 'failed'
    assert 'worker stopped' in svc.get_job(job.job_id).message


def test_busy_automatic_queue_has_a_bounded_wait(db, monkeypatch):
    seed_dataset(db)
    svc = service(db)
    job = svc.queue_automatic('dataset-test', actor())
    monkeypatch.setattr(svc.settings, 'model_lock_seconds', 0)
    svc.execute_automatic(job.job_id, actor())
    assert svc.get_job(job.job_id).status == 'failed'
    assert 'remained busy' in svc.get_job(job.job_id).message
