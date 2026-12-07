from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends
from pymongo.database import Database

from app.repositories.base import BaseRepository, get_database


class ReviewRepository(BaseRepository):
    def payment_exists(self, run_id: str, transaction_id: str) -> bool:
        run = self.db.model_runs.find_one({'run_id': run_id}, {'dataset_id': 1})
        return bool(
            run
            and self.db.transactions.find_one(
                {'dataset_id': run['dataset_id'], 'transaction_id': transaction_id}, {'_id': 1}
            )
        )

    def remove(self, review_id: Any) -> None:
        self.db.reviews.delete_one({'_id': review_id})

    def latest(self, run_id: str, transaction_id: str) -> dict[str, Any] | None:
        return self.db.reviews.find_one(
            {'run_id': run_id, 'transaction_id': transaction_id},
            sort=[('created_at', -1), ('_id', -1)],
        )

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        doc = {**doc, 'created_at': datetime.now(UTC)}
        result = self.db.reviews.insert_one(doc)
        doc['_id'] = result.inserted_id
        return doc

    def list(self, run_id: str, limit: int = 200) -> list[dict[str, Any]]:
        return list(self.db.reviews.find({'run_id': run_id}).sort('created_at', -1).limit(limit))

    def investigation_yield(self, run_id: str) -> float | None:
        result = list(
            self.db.reviews.aggregate(
                [
                    {'$match': {'run_id': run_id}},
                    {'$sort': {'created_at': -1, '_id': -1}},
                    {'$group': {'_id': '$transaction_id', 'status': {'$first': '$status'}}},
                    {
                        '$group': {
                            '_id': None,
                            'total': {'$sum': 1},
                            'findings': {
                                '$sum': {'$cond': [{'$eq': ['$status', 'Confirmed Finding']}, 1, 0]}
                            },
                        }
                    },
                ]
            )
        )
        if not result or not result[0]['total']:
            return None
        return float(result[0]['findings'] / result[0]['total'])


def get_review_repository(db: Annotated[Database[Any], Depends(get_database)]) -> ReviewRepository:
    return ReviewRepository(db)
