from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

from app.core.config import get_settings
from app.model_worker import run_once
from app.repositories.models import ModelRepository
from app.repositories.settings import SettingsRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.auth import AuthUser
from app.schemas.models import RunRequest
from app.services.model_service import ModelService

from .conftest import create_user, login
from .test_integration import seed_dataset


def worker_fixture(db):
    seed_dataset(db)
    identity = create_user(db, 'worker@example.com', 'admin')
    actor = AuthUser(id=identity, email='worker@example.com', role='admin', is_active=True)
    settings = get_settings().model_copy(update={'model_execution_mode': 'worker'})
    service = ModelService(
        ModelRepository(db), TransactionRepository(db), SettingsRepository(db), MagicMock(), settings
    )
    return actor, settings, service


def test_queued_job_survives_restart_and_executes_once(db):
    actor, settings, service = worker_fixture(db)
    job = service.start_job(RunRequest(model='if', n_estimators=50), actor)
    db.jobs.update_one(
        {'job_id': job.job_id}, {'$set': {'updated_at': datetime.now(UTC) - timedelta(days=2)}}
    )
    assert ModelRepository(db).recover_stale_jobs(300) == 0
    assert service.get_job(job.job_id).status == 'queued'
    assert db.model_runs.count_documents({}) == 0
    assert run_once(db, settings)
    assert service.get_job(job.job_id).status == 'completed'
    assert db.jobs.find_one({'job_id': job.job_id})['attempts'] == 1
    assert not run_once(db, settings)
    assert db.model_runs.count_documents({}) == 1


def test_claim_is_exclusive_and_stale_worker_cannot_publish(db):
    actor, settings, service = worker_fixture(db)
    job = service.start_job(RunRequest(model='if'), actor)
    claimed = service.models.claim_queued(300)
    assert claimed and not ModelRepository(db).claim_queued(300)
    service.models.execution_token = 'wrong-token'
    import pytest

    with pytest.raises(RuntimeError, match='no longer owns'):
        service.models.update_job(job.job_id, status='completed')
    assert db.jobs.find_one({'job_id': job.job_id})['status'] == 'running'


def test_disabled_actor_fails_without_training(db):
    actor, settings, service = worker_fixture(db)
    job = service.start_job(RunRequest(model='if'), actor)
    db.users.update_many({}, {'$set': {'is_active': False}})
    assert run_once(db, settings)
    assert service.get_job(job.job_id).status == 'failed'
    assert db.model_runs.count_documents({}) == 0


def test_cancel_requires_admin_and_queued_job_never_runs(client, db, monkeypatch):
    actor, settings, service = worker_fixture(db)
    monkeypatch.setenv('MODEL_EXECUTION_MODE', 'worker')
    get_settings.cache_clear()
    _, headers = login(client, actor.email)
    job = service.start_job(RunRequest(model='if'), actor)
    assert client.post(f'/api/models/jobs/{job.job_id}/cancel').status_code == 401
    assert client.post(f'/api/models/jobs/{job.job_id}/cancel', headers=headers).status_code == 200
    assert not run_once(db, settings)
    assert db.model_runs.count_documents({}) == 0


def test_vercel_preserves_upload_but_disables_training(db, monkeypatch):
    actor, settings, service = worker_fixture(db)
    monkeypatch.setenv('VERCEL', '1')
    import pytest
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        service.start_job(RunRequest(model='if'), actor)
    assert error.value.status_code == 409
    job = service.queue_automatic('dataset-test', actor)
    assert job.status == 'failed' and 'Dataset saved' in job.message
    assert not run_once(db, settings)


def test_test_suite_cannot_inherit_live_database_or_evaluator_settings():
    from urllib.parse import urlsplit

    settings = get_settings()
    assert settings.mongo_db == 'path_test'
    target = urlsplit(settings.mongo_uri)
    assert (target.hostname, target.path) == ('localhost', '/path_test')
    assert settings.forensic_evaluation_mongo_uri is None


def test_manual_worker_queue_cannot_accumulate_unbounded_requests(db):
    import pytest
    from fastapi import HTTPException

    actor, settings, service = worker_fixture(db)
    first = service.start_job(RunRequest(model='if'), actor)
    with pytest.raises(HTTPException) as error:
        service.start_job(RunRequest(model='dif'), actor)
    assert error.value.status_code == 409
    assert db.jobs.count_documents({'status': 'queued'}) == 1
    assert db.locks.count_documents({}) == 0
    assert service.get_job(first.job_id).status == 'queued'


def test_concurrent_automatic_requests_create_one_job(db):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from fastapi import HTTPException

    actor, settings, service = worker_fixture(db)
    ready = threading.Barrier(4)

    def enqueue(_):
        ready.wait()
        try:
            return service.queue_automatic('dataset-test', actor).job_id
        except HTTPException as error:
            assert error.status_code == 409
            return None

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(enqueue, range(4)))
    identities = {value for value in results if value is not None}
    assert len(identities) == 1
    assert db.jobs.count_documents({}) == 1
    assert service.queue_automatic('dataset-test', actor).job_id in identities
    assert db.locks.count_documents({}) == 0
