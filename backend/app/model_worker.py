"""Persistent local model worker. Queued work survives API/process restarts."""

import logging
import signal
import threading
from typing import Any

from pymongo.database import Database

from app.core.cache import get_cache
from app.core.config import Settings, get_settings
from app.db.mongo import get_db
from app.repositories.models import ModelRepository
from app.repositories.settings import SettingsRepository
from app.repositories.transactions import TransactionRepository
from app.repositories.users import UserRepository
from app.schemas.auth import AuthUser
from app.schemas.enums import ModelName
from app.schemas.models import RunRequest
from app.services.model_service import ModelService

logger = logging.getLogger(__name__)


def run_once(db: Database[Any], settings: Settings) -> bool:
    repository = ModelRepository(db)
    repository.recover_stale_jobs(settings.model_lock_seconds)
    job = repository.claim_queued(settings.model_lock_seconds)
    if not job:
        return False
    repository.execution_token = job['worker_token']
    try:
        # Recheck current permissions instead of persisting passwords, tokens or stale roles.
        user = UserRepository(db).get_by_id(job['created_by'])
        if not user or not user.get('is_active') or user.get('role') not in {'admin', 'analyst', 'reviewer'}:
            raise ValueError('Requesting account no longer has analysis access')
        actor = AuthUser(id=str(user['_id']), **{k: user[k] for k in ('email', 'role', 'is_active')})
        dispatch = job['dispatch']
        bodies = (
            [RunRequest(model=model) for model in ModelName]
            if dispatch.get('automatic')
            else [RunRequest.model_validate(dispatch['request'])]
        )
        service = ModelService(
            repository, TransactionRepository(db), SettingsRepository(db), get_cache(settings), settings
        )
        service._execute(job['job_id'], bodies, actor, job['dataset_id'])
    except Exception:
        logger.exception('model_worker_failed', extra={'job_id': job['job_id']})
        # Failed work requires an explicit retry; never replay protected research automatically.
        db.jobs.update_one(
            {'job_id': job['job_id'], 'worker_token': job['worker_token'], 'status': 'running'},
            {
                '$set': {
                    'status': 'failed',
                    'message': 'Worker failed. Retry analysis or inspect server logs.',
                }
            },
        )
    finally:
        repository.release_lock(job['job_id'])
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    if settings.model_execution_mode != 'worker':
        raise RuntimeError('Set MODEL_EXECUTION_MODE=worker for this process and the API')
    stopped = threading.Event()
    for event in (signal.SIGINT, signal.SIGTERM):
        signal.signal(event, lambda *_: stopped.set())
    db = get_db(settings)
    while not stopped.is_set():
        try:
            if run_once(db, settings):
                continue
        except Exception:
            logger.exception('model_worker_poll_failed')
        stopped.wait(2)


if __name__ == '__main__':
    main()
