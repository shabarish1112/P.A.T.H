from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import Depends
from pymongo import ReturnDocument
from pymongo.database import Database

from app.repositories.base import BaseRepository, get_database
from app.repositories.leases import LeaseRepository


class ModelRepository(BaseRepository):
    execution_token: str | None = None

    def claim_queued(self, seconds: int) -> dict[str, Any] | None:
        row = self.db.jobs.find_one(
            {'status': 'queued', 'dispatch': {'$exists': True}}, sort=[('created_at', 1)]
        )
        if not row or not self.acquire_lock(row['job_id'], seconds):
            return None
        import uuid

        token = uuid.uuid4().hex
        claimed = self.db.jobs.find_one_and_update(
            {'job_id': row['job_id'], 'status': 'queued'},
            {
                '$set': {'status': 'running', 'worker_token': token, 'updated_at': datetime.now(UTC)},
                '$inc': {'attempts': 1},
            },
            return_document=ReturnDocument.AFTER,
        )
        if not claimed:
            self.release_lock(row['job_id'])
        return claimed

    def acquire_lock(self, job_id: str, seconds: int = 300) -> bool:
        return LeaseRepository(self.db).acquire('model_run', job_id, seconds)

    def heartbeat(self, job_id: str, seconds: int) -> bool:
        return LeaseRepository(self.db).renew('model_run', job_id, seconds)

    def release_lock(self, job_id: str) -> None:
        LeaseRepository(self.db).release('model_run', job_id)

    def recover_stale_jobs(self, seconds: int) -> int:
        cutoff = datetime.now(UTC) - timedelta(seconds=seconds)
        result = self.db.jobs.update_many(
            {
                'updated_at': {'$lt': cutoff},
                '$or': [
                    {'status': 'running'},
                    {'status': 'queued', 'dispatch': {'$exists': False}},
                ],
            },
            {
                '$set': {
                    'status': 'failed',
                    'message': 'Worker stopped before completion',
                    'updated_at': datetime.now(UTC),
                }
            },
        )
        return result.modified_count

    def create_job(self, job_id: str, actor_id: str) -> dict[str, Any]:
        now = datetime.now(UTC)
        doc = {
            'job_id': job_id,
            'status': 'queued',
            'progress': 0,
            'message': 'Queued',
            'run_id': None,
            'created_at': now,
            'updated_at': now,
            'created_by': actor_id,
        }
        self.db.jobs.insert_one(doc)
        return doc

    def update_job(self, job_id: str, **fields: Any) -> None:
        fields['updated_at'] = datetime.now(UTC)
        scope: dict[str, Any] = {'job_id': job_id}
        if self.execution_token:
            scope.update(worker_token=self.execution_token, status='running')
        result = self.db.jobs.update_one(scope, {'$set': fields})
        if self.execution_token and result.matched_count != 1:
            raise RuntimeError('Worker no longer owns this job')

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        return self.db.jobs.find_one({'job_id': job_id})

    def insert_run(self, run_doc: dict[str, Any]) -> None:
        self.db.model_runs.insert_one(run_doc)

    def insert_anomalies(self, anomalies: list[dict[str, Any]]) -> None:
        if anomalies:
            self.db.anomalies.insert_many(anomalies, ordered=True)

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        return list(self.db.model_runs.find().sort('created_at', -1).limit(limit))

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self.db.model_runs.find_one({'run_id': run_id})

    def published_run(self, dataset_id: str, run_id: str) -> dict[str, Any] | None:
        row = self.db.model_runs.find_one({'dataset_id': dataset_id, 'run_id': run_id})
        if not row:
            return None
        active = self.db.settings.find_one({'_id': 'active_run_id', 'value': run_id})
        completed = self.db.jobs.find_one(
            {
                'status': 'completed',
                'dataset_id': dataset_id,
                '$or': [{'run_id': run_id}, {'model_runs.' + str(row.get('model', 'if')): run_id}],
            },
            {'_id': 1},
        )
        return row if active or completed else None

    def published_runs(self, dataset_id: str, limit: int = 50) -> list[dict[str, Any]]:
        candidates = list(
            self.db.model_runs.find({'dataset_id': dataset_id}).sort('created_at', -1).limit(limit)
        )
        active = self.db.settings.find_one({'_id': 'active_run_id'})
        if active and not any(r['run_id'] == active.get('value') for r in candidates):
            row = self.db.model_runs.find_one({'dataset_id': dataset_id, 'run_id': active['value']})
            if row:
                candidates.append(row)
        ids = [r['run_id'] for r in candidates]
        visible = {active.get('value')} if active else set()
        for job in self.db.jobs.find(
            {
                'status': 'completed',
                'dataset_id': dataset_id,
                '$or': [
                    {'run_id': {'$in': ids}},
                    *[{'model_runs.' + model: {'$in': ids}} for model in ('if', 'eif', 'dif')],
                ],
            },
            {'run_id': 1, 'model_runs': 1},
        ):
            visible.add(job.get('run_id'))
            visible.update(job.get('model_runs', {}).values())
        return [r for r in candidates if r['run_id'] in visible]

    def previous_run(self, current_run_id: str) -> dict[str, Any] | None:
        current = self.get_run(current_run_id)
        if not current:
            return None
        return next(
            (
                row
                for row in self.published_runs(current['dataset_id'])
                if row.get('model') == current.get('model') and row['created_at'] < current['created_at']
            ),
            None,
        )


def get_model_repository(db: Annotated[Database[Any], Depends(get_database)]) -> ModelRepository:
    return ModelRepository(db)
