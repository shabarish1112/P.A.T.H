from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi import HTTPException

from app.schemas.auth import AuthUser
from app.schemas.enums import ReviewStatus, Role
from app.schemas.reviews import ReviewBody
from app.services.review_service import ReviewService


class FakeSettingsRepo:
    def active_run_id(self):
        return 'run-1'

    def get(self, key: str):
        return 'run-1' if key == 'active_run_id' else None


class FakeCache:
    def invalidate(self, prefix: str) -> None:
        self.prefix = prefix


class FakeReviews:
    def __init__(self) -> None:
        self.events = []

    def payment_exists(self, run_id: str, transaction_id: str) -> bool:
        return transaction_id == 'TX-1'

    def remove(self, review_id: str) -> None:
        self.events = [event for event in self.events if event['_id'] != review_id]

    def latest(self, run_id: str, transaction_id: str):
        return self.events[-1] if self.events else None

    def create(self, doc: dict):
        out = {**doc, '_id': str(len(self.events) + 1), 'created_at': datetime.now(UTC)}
        self.events.append(out)
        return out


def actor(user_id: str, role: Role) -> AuthUser:
    return AuthUser(id=user_id, email=f'{user_id}@example.com', role=role, is_active=True)


def test_reviewer_separation_of_duties_requires_second_actor() -> None:
    repo = FakeReviews()
    service = ReviewService(repo, FakeSettingsRepo(), FakeCache())
    reviewer = actor('r1', Role.reviewer)
    other = actor('r2', Role.reviewer)

    service.create(
        'TX-1',
        ReviewBody(status=ReviewStatus.escalated, note='Escalate'),
        reviewer,
    )
    with pytest.raises(HTTPException) as exc:
        service.create(
            'TX-1',
            ReviewBody(status=ReviewStatus.false_alert, note='Reverse my own decision'),
            reviewer,
        )
    assert exc.value.status_code == 409

    service.create(
        'TX-1',
        ReviewBody(status=ReviewStatus.pending_review, note='Second-person review'),
        other,
    )
    result = service.create(
        'TX-1',
        ReviewBody(status=ReviewStatus.false_alert, note='Now permitted'),
        reviewer,
    )
    assert result.status == ReviewStatus.false_alert


def test_missing_payment_and_failed_audit_leave_no_review(client, db, monkeypatch):
    from app.services.audit_service import AuditService

    from .conftest import create_user, login

    create_user(db, 'review-regression@example.com', 'reviewer')
    _, headers = login(client, 'review-regression@example.com')
    db.settings.insert_many(
        [
            {'_id': 'active_dataset_id', 'value': 'dataset'},
            {'_id': 'active_run_id', 'value': 'run'},
        ]
    )
    db.model_runs.insert_one({'dataset_id': 'dataset', 'run_id': 'run'})
    db.transactions.insert_one({'dataset_id': 'archived', 'transaction_id': 'TX-1'})
    body = {'status': 'Escalated', 'note': 'Review requested'}
    assert client.put('/api/reviews/TX-1', json=body, headers=headers).status_code == 404
    db.transactions.insert_one({'dataset_id': 'dataset', 'transaction_id': 'TX-1'})

    def fail(*args, **kwargs):
        raise RuntimeError('Audit unavailable')

    monkeypatch.setattr(AuditService, 'record', fail)
    with pytest.raises(RuntimeError, match='Audit unavailable'):
        client.put('/api/reviews/TX-1', json=body, headers=headers)
    assert db.reviews.count_documents({}) == 0


def test_dataset_delete_removes_operational_children(db):
    from app.repositories.datasets import DatasetRepository

    db.datasets.insert_many([{'dataset_id': 'old'}, {'dataset_id': 'current'}])
    db.model_runs.insert_many(
        [
            {'dataset_id': 'old', 'run_id': 'old-run'},
            {'dataset_id': 'current', 'run_id': 'current-run'},
        ]
    )
    db.reviews.insert_many([{'run_id': 'old-run'}, {'run_id': 'current-run'}])
    db.settings.insert_one({'_id': 'active_run_id', 'value': 'old-run'})
    for name in ('transactions', 'anomalies', 'jobs', 'entity_masters', 'bundle_chunks', 'supervised_models'):
        db[name].insert_many([{'dataset_id': 'old'}, {'dataset_id': 'current'}])
    DatasetRepository(db).delete('old')
    for name in (
        'datasets',
        'model_runs',
        'transactions',
        'anomalies',
        'jobs',
        'entity_masters',
        'bundle_chunks',
        'supervised_models',
    ):
        assert db[name].distinct('dataset_id') == ['current']
    assert db.reviews.distinct('run_id') == ['current-run']
    assert db.settings.find_one({'_id': 'active_run_id'}) is None
