from __future__ import annotations

import re
from typing import Any

from app.repositories.base import BaseRepository
from app.schemas.profiles import EntityKind


class ProfileRepository(BaseRepository):
    @staticmethod
    def field(kind: EntityKind) -> str:
        return 'vendor' if kind == 'vendors' else 'agency'

    def summaries(
        self,
        dataset_id: str,
        kind: EntityKind,
        query: str = '',
        cursor: str = '',
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        field = self.field(kind)
        filt: dict[str, Any] = {'dataset_id': dataset_id}
        conditions: list[dict[str, Any]] = []
        if query:
            conditions.append({field: {'$regex': re.escape(query), '$options': 'i'}})
        if cursor:
            conditions.append({field: {'$gt': cursor}})
        if conditions:
            filt['$and'] = conditions
        return list(
            self.db.transactions.aggregate(
                [
                    {'$match': filt},
                    {
                        '$group': {
                            '_id': f'${field}',
                            'transaction_count': {'$sum': 1},
                            'total_paise': {'$sum': '$amount_paise'},
                            'average_paise': {'$avg': '$amount_paise'},
                            'first_payment': {'$min': '$date'},
                            'last_payment': {'$max': '$date'},
                        }
                    },
                    {'$sort': {'_id': 1}},
                    {'$limit': limit + 1},
                ]
            )
        )

    def detail(self, dataset_id: str, kind: EntityKind, name: str, run_id: str | None) -> dict[str, Any]:
        filt = {'dataset_id': dataset_id, self.field(kind): name}
        summary = list(
            self.db.transactions.aggregate(
                [
                    {'$match': filt},
                    {
                        '$group': {
                            '_id': None,
                            'transaction_count': {'$sum': 1},
                            'total_paise': {'$sum': '$amount_paise'},
                            'average_paise': {'$avg': '$amount_paise'},
                            'first_payment': {'$min': '$date'},
                            'last_payment': {'$max': '$date'},
                        }
                    },
                ]
            )
        )
        if not summary or not summary[0]['transaction_count']:
            return {}
        history = list(
            self.db.transactions.aggregate(
                [
                    {'$match': filt},
                    {
                        '$group': {
                            '_id': {'$dateToString': {'format': '%Y-%m', 'date': '$date'}},
                            'count': {'$sum': 1},
                            'total_paise': {'$sum': '$amount_paise'},
                        }
                    },
                    {'$sort': {'_id': -1}},
                    {'$limit': 24},
                ]
            )
        )
        alert_filter = {**filt, 'run_id': run_id}
        return {
            'summary': {**summary[0], 'name': name},
            'history': [
                {'month': row['_id'], **{k: v for k, v in row.items() if k != '_id'}}
                for row in reversed(history)
            ],
            'recent': list(self.db.transactions.find(filt).sort([('date', -1), ('_id', -1)]).limit(10)),
            'alerts': list(self.db.anomalies.find(alert_filter).sort('rank', 1).limit(20)) if run_id else [],
            'selected': self.db.anomalies.count_documents(alert_filter) if run_id else 0,
            'critical': self.db.anomalies.count_documents({**alert_filter, 'risk': 'Critical'})
            if run_id
            else 0,
        }
