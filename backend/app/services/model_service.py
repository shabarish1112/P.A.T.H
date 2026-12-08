from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import numpy as np
from fastapi import HTTPException, status
from numpy.typing import NDArray

from app.core.cache import CacheBackend
from app.core.config import Settings
from app.ml.engine import run_model
from app.ml.features import engineer_features
from app.repositories.leases import LeaseRepository
from app.repositories.models import ModelRepository
from app.repositories.settings import SettingsRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.auth import AuthUser
from app.schemas.enums import ModelName
from app.schemas.models import ModelJobResponse, RunRequest

logger = logging.getLogger(__name__)


class ModelService:
    def __init__(
        self,
        models: ModelRepository,
        transactions: TransactionRepository,
        settings_repo: SettingsRepository,
        cache: CacheBackend,
        settings: Settings,
    ) -> None:
        self.models = models
        self.transactions = transactions
        self.settings_repo = settings_repo
        self.cache = cache
        self.settings = settings

    def start_job(self, body: RunRequest, actor: AuthUser) -> ModelJobResponse:
        if os.environ.get('VERCEL') == '1':
            raise HTTPException(
                409, 'Analysis requires the persistent local model worker; hosted training is unavailable'
            )
        dataset_id = self.settings_repo.get('active_dataset_id')
        if not dataset_id:
            raise HTTPException(status_code=409, detail='No active dataset')
        if self.transactions.exceeds_row_limit(dataset_id, self.settings.ml_max_rows):
            raise HTTPException(status_code=413, detail='Dataset exceeds ML_MAX_ROWS')
        job_id = uuid.uuid4().hex
        if not self.models.acquire_lock(job_id, self.settings.model_lock_seconds):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail='A model run is already in progress'
            )
        try:
            if self.settings.model_execution_mode == 'worker' and self.models.db.jobs.find_one(
                {'status': {'$in': ['queued', 'running']}}, {'_id': 1}
            ):
                raise HTTPException(409, 'A model request is already queued or running')
            doc = self.models.create_job(job_id, actor.id)
            self.models.update_job(
                job_id, dataset_id=dataset_id, dispatch={'request': body.model_dump(mode='json')}
            )
            doc['dataset_id'] = dataset_id
            if self.settings.model_execution_mode == 'worker':
                self.models.release_lock(job_id)
            return self._serialize_job(doc)
        except Exception:
            self.models.release_lock(job_id)
            raise

    def execute_job(self, job_id: str, body: RunRequest, actor: AuthUser) -> None:
        doc = self.models.get_job(job_id) or {}
        self._execute(
            job_id, [body], actor, doc.get('dataset_id') or self.settings_repo.get('active_dataset_id')
        )

    def queue_automatic(self, dataset_id: str, actor: AuthUser) -> ModelJobResponse:
        job_id = uuid.uuid4().hex
        lease = LeaseRepository(self.models.db)
        name = 'automatic-queue:' + dataset_id
        scope = {'dataset_id': dataset_id, 'automatic': True, 'status': {'$in': ['queued', 'running']}}
        if not lease.acquire(name, job_id, 30):
            existing = self.models.db.jobs.find_one(scope)
            if existing:
                return self._serialize_job(existing)
            raise HTTPException(409, 'Automatic analysis is being queued; refresh its progress')
        try:
            doc = self.models.db.jobs.find_one(scope)
            if doc:
                return self._serialize_job(doc)
            self.models.create_job(job_id, actor.id)
            self.models.update_job(
                job_id,
                dataset_id=dataset_id,
                automatic=True,
                dispatch={'automatic': True},
                message='Queued: awaiting the persistent model worker (IF, EIF-lite and DIF-lite)',
            )
            self.models.db.datasets.update_one(
                {'dataset_id': dataset_id}, {'$set': {'analysis_job_id': job_id}}
            )
            if os.environ.get('VERCEL') == '1':
                self.models.update_job(
                    job_id,
                    status='failed',
                    progress=100,
                    message=(
                        'Dataset saved. Analysis requires a persistent local worker; '
                        'hosted training is unavailable.'
                    ),
                )
            return self.get_job(job_id)
        finally:
            lease.release(name, job_id)

    def latest_automatic(self) -> ModelJobResponse | None:
        dataset_id = self.settings_repo.get('active_dataset_id')
        doc = (
            self.models.db.jobs.find_one(
                {'dataset_id': dataset_id, 'automatic': True}, sort=[('created_at', -1)]
            )
            if dataset_id
            else None
        )
        return self.get_job(str(doc['job_id'])) if doc else None

    def execute_automatic(self, job_id: str, actor: AuthUser) -> None:
        doc = self.models.get_job(job_id)
        if not doc or doc['status'] in ('completed', 'failed'):
            return
        dataset_id = doc['dataset_id']
        deadline = time.monotonic() + self.settings.model_lock_seconds
        while time.monotonic() < deadline:
            current = self.models.get_job(job_id)
            if not current or current['status'] in ('completed', 'failed'):
                return
            if self.settings_repo.get('active_dataset_id') != dataset_id:
                self.models.update_job(
                    job_id,
                    status='failed',
                    progress=100,
                    message='A newer upload replaced this dataset; its own analysis will run.',
                )
                return
            if self.models.acquire_lock(job_id, self.settings.model_lock_seconds):
                self._execute(job_id, [RunRequest(model=model) for model in ModelName], actor, dataset_id)
                return
            self.models.update_job(job_id, message='Waiting for the current model run to finish')
            time.sleep(1)
        self.models.update_job(
            job_id,
            status='failed',
            progress=100,
            message='Analysis could not start while another model remained busy. Retry automatic analysis.',
        )

    def _execute(self, job_id: str, bodies: list[RunRequest], actor: AuthUser, dataset_id: str) -> None:
        stopped = threading.Event()
        staged_runs: list[str] = []
        activated = False

        def heartbeat() -> None:
            while not stopped.wait(self.settings.model_lock_seconds / 3):
                if not self.models.heartbeat(job_id, self.settings.model_lock_seconds):
                    return
                self.models.update_job(job_id)

        worker = threading.Thread(target=heartbeat, daemon=True)
        worker.start()
        try:
            self.models.update_job(job_id, status='running', progress=5, message='Loading transactions')
            if not dataset_id or self.settings_repo.get('active_dataset_id') != dataset_id:
                raise ValueError('The uploaded dataset is no longer active')
            rows = list(self.transactions.iter_for_dataset(dataset_id, self.settings.ml_max_rows + 1))
            if len(rows) > self.settings.ml_max_rows:
                raise ValueError('Dataset exceeds ML_MAX_ROWS')
            if len(rows) < 2:
                raise ValueError('At least two transactions are required')
            self.models.update_job(job_id, progress=20, message='Engineering contextual features')
            matrix, insights = engineer_features(rows)
            labels: NDArray[np.int_] | None = np.array(
                [1 if row.get('injected_anomaly') is True else 0 for row in rows], dtype=int
            )
            if labels is not None and labels.sum() == 0:
                labels = None
            model_runs: dict[str, str] = {}
            for position, body in enumerate(bodies):
                if (self.models.get_job(job_id) or {}).get('cancel_requested'):
                    raise RuntimeError('Analysis cancelled at a safe checkpoint')
                if self.settings_repo.get('active_dataset_id') != dataset_id:
                    raise RuntimeError('Active dataset changed during the run')
                self.models.update_job(
                    job_id,
                    progress=25 + int(65 * position / len(bodies)),
                    message=f'Running {body.model.value.upper()} ({position + 1}/{len(bodies)})',
                )
                run_id = uuid.uuid4().hex
                staged_runs.append(run_id)
                self.models.update_job(job_id, staged_run_ids=staged_runs)
                self._store_run(run_id, dataset_id, rows, matrix, insights, labels, body, actor)
                model_runs[body.model.value] = run_id
                self.models.update_job(job_id, model_runs=model_runs)
            run_id = model_runs[bodies[0].model.value]
            if (self.models.get_job(job_id) or {}).get('cancel_requested'):
                raise RuntimeError('Analysis cancelled at a safe checkpoint')
            self.models.update_job(job_id, message='Publishing completed analysis')
            if not self.models.heartbeat(job_id, self.settings.model_lock_seconds):
                raise RuntimeError('Model lease expired')
            if self.settings_repo.get('active_dataset_id') != dataset_id:
                raise RuntimeError('Active dataset changed during the run')
            self.settings_repo.set('active_run_id', run_id)
            activated = True
            self.cache.invalidate('analytics:')
            self.cache.invalidate('anomalies:')
            self.models.update_job(
                job_id,
                status='completed',
                progress=100,
                message='IF, EIF and DIF completed. Dashboard uses IF.' if len(bodies) > 1 else 'Completed',
                run_id=run_id,
            )
        except Exception as error:
            logger.exception('model_job_failed', extra={'job_id': job_id, 'actor_id': actor.id})
            if not activated and staged_runs and self.settings_repo.get('active_run_id') not in staged_runs:
                self.models.db.anomalies.delete_many({'run_id': {'$in': staged_runs}})
                self.models.db.model_runs.delete_many({'run_id': {'$in': staged_runs}})
            message = {
                'Dataset exceeds ML_MAX_ROWS': (
                    'Too many payments for automatic analysis. '
                    'Reduce the dataset to ML_MAX_ROWS or raise the configured limit.'
                ),
                'At least two transactions are required': (
                    'Automatic analysis needs at least two accepted payments.'
                ),
            }.get(
                str(error), 'Analysis failed. Retry automatic analysis or check server logs with the job id.'
            )
            if str(error) == 'Analysis cancelled at a safe checkpoint':
                message = str(error)
            self.models.update_job(
                job_id,
                status='failed',
                progress=100,
                model_runs={},
                message=message,
            )
        finally:
            stopped.set()
            worker.join(timeout=2)
            self.models.release_lock(job_id)

    def _store_run(
        self,
        run_id: str,
        dataset_id: str,
        rows: list[dict[str, Any]],
        matrix: NDArray,
        insights: list[dict[str, float | int | str]],
        labels: NDArray[np.int_] | None,
        body: RunRequest,
        actor: AuthUser,
    ) -> None:
        result = run_model(
            matrix,
            body.model,
            body.top_k,
            body.n_estimators,
            body.random_state,
            self.settings.ml_n_jobs,
            labels=labels,
            include_umap=body.include_umap,
            umap_max_rows=self.settings.ml_umap_max_rows,
        )
        now = datetime.now(UTC)
        top_count = min(body.top_k, len(rows))
        anomalies: list[dict[str, Any]] = []
        for rank_position, row_index in enumerate(result.ranking[:top_count], start=1):
            row = rows[int(row_index)]
            anomalies.append(
                {
                    'run_id': run_id,
                    'dataset_id': dataset_id,
                    'transaction_id': str(row['transaction_id']),
                    'rank': rank_position,
                    'score': float(result.scores[row_index]),
                    'risk': result.risks[row_index].value,
                    'amount_paise': int(row['amount_paise']),
                    'agency': str(row['agency']),
                    'scheme': str(row['scheme']),
                    'vendor': str(row['vendor']),
                    'district': str(row['district']),
                    'path_insight': insights[row_index],
                    'pca': [float(value) for value in result.pca[row_index]],
                }
            )
        run_doc = {
            'run_id': run_id,
            'model': body.model.value,
            'dataset_id': dataset_id,
            'top_k': top_count,
            'n_estimators': body.n_estimators,
            'random_state': body.random_state,
            'include_umap': body.include_umap,
            'metrics': result.metrics,
            'umap': result.umap.tolist() if result.umap is not None else None,
            'created_at': now,
            'created_by': actor.id,
        }
        self.models.insert_run(run_doc)
        self.models.insert_anomalies(anomalies)

    def get_job(self, job_id: str) -> ModelJobResponse:
        doc = self.models.get_job(job_id)
        if not doc:
            raise HTTPException(status_code=404, detail='Job not found')
        updated = doc['updated_at']
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=UTC)
        if (doc['status'] == 'running' or (doc['status'] == 'queued' and not doc.get('dispatch'))) and (
            datetime.now(UTC) - updated
        ).total_seconds() > self.settings.model_lock_seconds:
            self.models.update_job(
                job_id,
                status='failed',
                progress=100,
                message='The analysis worker stopped. Retry automatic analysis.',
            )
            doc = self.models.get_job(job_id) or doc
        return self._serialize_job(doc)

    @staticmethod
    def _serialize_job(doc: dict[str, Any]) -> ModelJobResponse:
        return ModelJobResponse(
            job_id=str(doc['job_id']),
            status=str(doc['status']),
            progress=int(doc['progress']),
            message=str(doc['message']),
            run_id=doc.get('run_id'),
            created_at=doc['created_at'],
            updated_at=doc['updated_at'],
            dataset_id=doc.get('dataset_id'),
            automatic=doc.get('automatic', False),
            model_runs=doc.get('model_runs', {}),
        )
