from __future__ import annotations

import hashlib

from fastapi import HTTPException

from app.repositories.profiles import ProfileRepository
from app.repositories.settings import SettingsRepository
from app.schemas.profiles import EntityKind, EntityProfile, EntitySummary, ProfileList, ProfilePayment


class ProfileService:
    def __init__(self, repo: ProfileRepository, settings: SettingsRepository) -> None:
        self.repo = repo
        self.settings = settings

    def list(self, kind: EntityKind, query: str, cursor: str, limit: int) -> ProfileList:
        dataset_id = self.settings.get('active_dataset_id')
        if not dataset_id:
            return ProfileList(dataset_id=None, items=[])
        rows = self.repo.summaries(dataset_id, kind, query, cursor, limit)
        return ProfileList(
            dataset_id=dataset_id,
            items=[EntitySummary.model_validate({**row, 'name': row['_id']}) for row in rows[:limit]],
            next_cursor=str(rows[limit - 1]['_id']) if len(rows) > limit else None,
        )

    def detail(self, kind: EntityKind, name: str) -> EntityProfile:
        dataset_id = self.settings.get('active_dataset_id')
        if not dataset_id:
            raise HTTPException(404, 'Upload a dataset before opening profiles.')
        run_id = self.settings.active_run_id()
        data = self.repo.detail(dataset_id, kind, name, run_id)
        if not data:
            raise HTTPException(404, 'No matching profile in the active dataset.')
        summary = EntitySummary.model_validate(data['summary'])
        master = self.repo.db.entity_masters.find_one({'dataset_id': dataset_id, 'kind': kind, 'name': name})
        return EntityProfile(
            dataset_id=dataset_id,
            run_id=run_id,
            kind=kind,
            summary=summary,
            entity_id=hashlib.sha256(f'{dataset_id}:{kind}:{name}'.encode()).hexdigest()[:24],
            selected_alerts=data['selected'],
            critical_alerts=data['critical'],
            selected_alert_rate=round(data['selected'] / summary.transaction_count * 100, 2)
            if run_id
            else None,
            history=data['history'],
            recent_payments=[ProfilePayment.model_validate(row) for row in data['recent']],
            alerts=[ProfilePayment.model_validate(row) for row in data['alerts']],
            master=master['master'] if master else None,
            prediction_summary=master['prediction_summary'] if master else None,
            scope_note='Profiles group exact names within this upload. Selected-alert rates count only saved '
            'Top-K alerts, not all unusual payments or confirmed findings. History shows up to 24 recorded '
            'months; recent payments show 10 records and alerts show up to 20. '
            'No fraud probability is calculated.',
        )
