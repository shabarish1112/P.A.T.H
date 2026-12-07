from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException

from app.repositories.anomalies import AnomalyRepository
from app.repositories.models import ModelRepository
from app.repositories.settings import SettingsRepository
from app.schemas.anomalies import AnomalyFilters, AnomalyListResponse, AnomalyResponse
from app.schemas.enums import RiskLevel
from app.services.dataset_service import neutralize_csv_cell
from app.services.payment_explanation import explain_payment

LABELS = {'if': 'IF', 'eif': 'EIF-lite', 'dif': 'DIF-lite'}
SEVERITY = {'Critical': 5, 'High': 4, 'Medium': 3, 'Low': 2, 'Normal': 1}


class AnomalyService:
    def __init__(self, repo: AnomalyRepository, settings_repo: SettingsRepository) -> None:
        self.repo = repo
        self.settings_repo = settings_repo

    def list(self, filters: AnomalyFilters) -> AnomalyListResponse:
        dataset_id = self.settings_repo.get('active_dataset_id')
        active = self.settings_repo.active_run_id()
        response = AnomalyListResponse(items=[], active_run_id=active, dataset_id=dataset_id)
        if not dataset_id:
            return response
        models = ModelRepository(self.repo.db)
        runs = models.published_runs(dataset_id)
        response.available_runs = [
            {
                'run_id': str(r['run_id']),
                'model': r.get('model'),
                'label': LABELS.get(str(r.get('model') or ''), 'Unknown model'),
                'created_at': r.get('created_at'),
            }
            for r in runs
        ]
        if filters.run_id:
            run = models.published_run(dataset_id, filters.run_id)
            if not run:
                raise HTTPException(404, 'Published model version unavailable in the active dataset')
            if filters.model and run.get('model') != filters.model.value:
                raise HTTPException(422, 'The model and selected version do not match')
        elif filters.model:
            run = next((r for r in runs if r.get('model') == filters.model.value), None)
        else:
            run = models.published_run(dataset_id, active) if active else None
        if not run:
            return response
        run_id = str(run['run_id'])
        response.selected_run_id = run_id
        response.selected_model_label = LABELS.get(str(run.get('model') or ''), 'Unknown model')
        response.scored_at = run.get('created_at')
        response.source_transactions = run.get('metrics', {}).get('rows')
        response.review_capacity = run.get('top_k')
        # Top-K is capped at 5000. Join only that bounded population, never the national ledger.
        saved = self.repo.list_for_run(run_id, 5000)
        unique = {str(r['transaction_id']): r for r in reversed(saved)}
        response.duplicate_alerts_suppressed = len(saved) - len(unique)
        sources = {
            str(r['transaction_id']): r
            for r in self.repo.db.transactions.find(
                {'dataset_id': dataset_id, 'transaction_id': {'$in': list(unique)}},
                {'date': 1, 'transaction_id': 1, 'contractor_id': 1, 'agency_id': 1},
            )
        }
        reviews = {
            r['_id']: r.get('status')
            for r in self.repo.db.reviews.aggregate(
                [
                    {'$match': {'run_id': run_id, 'transaction_id': {'$in': list(unique)}}},
                    {'$sort': {'created_at': -1, '_id': -1}},
                    {'$group': {'_id': '$transaction_id', 'status': {'$first': '$status'}}},
                ]
            )
        }
        records = []
        for txid, doc in unique.items():
            tx = sources.get(txid, {})
            observed_date = tx.get('date') or doc.get('date')
            review = reviews.get(txid) or 'Unreviewed'
            day = observed_date.date() if isinstance(observed_date, datetime) else None
            if filters.risk and doc.get('risk') != filters.risk.value:
                continue
            if any(
                value.strip().casefold() not in str(doc.get(field, '')).casefold()
                for field, value in (
                    ('vendor', filters.vendor),
                    ('agency', filters.agency),
                    ('scheme', filters.scheme),
                    ('district', filters.district),
                )
                if value.strip()
            ):
                continue
            haystack = ' '.join(
                str(doc.get(k, '')) for k in ('transaction_id', 'vendor', 'agency', 'scheme', 'district')
            )
            haystack += ' ' + str(tx.get('contractor_id', '')) + ' ' + str(tx.get('agency_id', ''))
            if filters.q.strip().casefold() not in haystack.casefold():
                continue
            if filters.review_status and review != filters.review_status:
                continue
            if (filters.date_from and (not day or day < filters.date_from)) or (
                filters.date_to and (not day or day > filters.date_to)
            ):
                continue
            amount = int(doc['amount_paise'])
            if (filters.min_amount is not None and amount < int(filters.min_amount * 100)) or (
                filters.max_amount is not None and amount > int(filters.max_amount * 100)
            ):
                continue
            population = response.source_transactions
            records.append(
                AnomalyResponse(
                    id=str(doc['_id']),
                    run_id=run_id,
                    transaction_id=txid,
                    rank=int(doc['rank']),
                    score=float(doc['score']),
                    risk=RiskLevel(doc['risk']),
                    amount_paise=amount,
                    agency=str(doc['agency']),
                    scheme=str(doc['scheme']),
                    vendor=str(doc['vendor']),
                    district=str(doc['district']),
                    path_insight=doc.get('path_insight', {}),
                    explanation=explain_payment(doc),
                    date=observed_date,
                    review_status=review,
                    model_label=response.selected_model_label,
                    scored_at=response.scored_at,
                    rank_percentile=round(100 * (population - int(doc['rank']) + 1) / population, 4)
                    if population and 0 < int(doc['rank']) <= population
                    else None,
                )
            )

        def sort_key(item: AnomalyResponse) -> tuple[Any, str]:
            observed = item.date
            timestamp = (
                (observed.replace(tzinfo=UTC) if observed.tzinfo is None else observed)
                .astimezone(UTC)
                .isoformat()
                if observed
                else ''
            )
            value = {
                'rank': item.rank,
                'score': item.score,
                'amount': item.amount_paise,
                'risk': SEVERITY.get(item.risk.value, 5),
                'transaction_id': item.transaction_id,
                'date': timestamp,
            }[filters.sort]
            return value, item.transaction_id

        records.sort(key=sort_key, reverse=filters.order == 'desc')
        response.total = len(records)
        response.items = records[filters.offset : filters.offset + filters.limit]
        return response

    def export(self, filters: AnomalyFilters) -> str:
        rows = self.list(filters.model_copy(update={'limit': 5000, 'offset': 0}))
        output = io.StringIO(newline='')
        writer = csv.writer(output)
        writer.writerow(
            [
                'dataset_id',
                'run_id',
                'model',
                'transaction_id',
                'rank',
                'score',
                'rank_percentile',
                'risk',
                'review_status',
                'amount_paise',
                'agency',
                'vendor',
                'scheme',
                'district',
                'date',
                'scored_at',
                'classification',
            ]
        )
        for row in rows.items:
            writer.writerow(
                [
                    neutralize_csv_cell(value)
                    for value in (
                        rows.dataset_id,
                        row.run_id,
                        row.model_label,
                        row.transaction_id,
                        row.rank,
                        row.score,
                        row.rank_percentile,
                        row.risk.value,
                        row.review_status,
                        row.amount_paise,
                        row.agency,
                        row.vendor,
                        row.scheme,
                        row.district,
                        row.date.isoformat() if row.date else '',
                        row.scored_at.isoformat() if row.scored_at else '',
                        row.evidence_classification,
                    )
                ]
            )
        return output.getvalue()
