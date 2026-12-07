from __future__ import annotations

from datetime import UTC, datetime

from app.core.cache import CacheBackend, cache_miss
from app.core.config import Settings
from app.repositories.anomalies import AnomalyRepository
from app.repositories.models import ModelRepository
from app.repositories.reviews import ReviewRepository
from app.repositories.settings import SettingsRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.analytics import (
    AnalyticsBreakdownItem,
    DeltaMetric,
    SummaryResponse,
    TrendPoint,
    TrendResponse,
)


def _delta(current: float | int, previous: float | int | None) -> DeltaMetric:
    delta = None
    if previous is not None and previous != 0:
        delta = round(((float(current) - float(previous)) / abs(float(previous))) * 100.0, 2)
    return DeltaMetric(value=current, previous=previous, delta_percent=delta)


class AnalyticsService:
    def __init__(
        self,
        anomalies: AnomalyRepository,
        models: ModelRepository,
        reviews: ReviewRepository,
        settings_repo: SettingsRepository,
        transactions: TransactionRepository,
        cache: CacheBackend,
        settings: Settings,
    ) -> None:
        self.anomalies = anomalies
        self.models = models
        self.reviews = reviews
        self.settings_repo = settings_repo
        self.transactions = transactions
        self.cache = cache
        self.settings = settings

    def summary(self) -> SummaryResponse:
        run_id = self.settings_repo.active_run_id()
        dataset_id = self.settings_repo.get('active_dataset_id')
        read_model = (
            self.transactions.db.intelligence_read_models.find_one(
                {'dataset_id': dataset_id, 'status': 'ready'}
            )
            or {}
        )
        cache_key = f'analytics:summary:{run_id}:{dataset_id}:{read_model.get("build_id", "source")}'
        cached = self.cache.get(cache_key)
        if cached is not cache_miss():
            return SummaryResponse.model_validate(cached)
        current_run = self.models.get_run(run_id) if run_id else None
        previous_run = self.models.previous_run(run_id) if run_id else None
        current_count = self.anomalies.count_for_run(run_id) if run_id else 0
        previous_count = self.anomalies.count_for_run(previous_run['run_id']) if previous_run else None
        current_flagged = self.anomalies.sum_flagged_volume(run_id) if run_id else 0
        previous_flagged = self.anomalies.sum_flagged_volume(previous_run['run_id']) if previous_run else None
        total_transactions = self.transactions.estimated_count(dataset_id) if dataset_id else 0
        previous_dataset_id = previous_run.get('dataset_id') if previous_run else None
        previous_total = (
            self.transactions.estimated_count(previous_dataset_id) if previous_dataset_id else None
        )
        if dataset_id and self.transactions.db.ecosystem_datasets.find_one(
            {'id': dataset_id, 'status': 'ready'}
        ):
            from app.government.finance import FinancialIntelligence
            from app.government.workflows import business_today
            from app.schemas.intelligence import FinancialFilters

            # A published cash generation is immutable; do not rescan it on every KPI refresh.
            net_key = f'finance:net:{dataset_id}:{read_model.get("build_id")}:{business_today()}'
            net = self.cache.get(net_key) if read_model.get('build_id') else cache_miss()
            if not isinstance(net, int):
                net = FinancialIntelligence(self.transactions.db, FinancialFilters()).expenditure()[
                    'net_disbursements_paise'
                ]
                if read_model.get('build_id'):
                    self.cache.set(net_key, net, 86400)
            total_disbursed = int(net)
            previous_disbursed = total_disbursed if previous_dataset_id == dataset_id else None
        else:
            total_disbursed = self.transactions.sum_amount_paise(dataset_id) if dataset_id else 0
            previous_disbursed = (
                self.transactions.sum_amount_paise(previous_dataset_id) if previous_dataset_id else None
            )
        response = SummaryResponse(
            total_disbursed_paise=_delta(total_disbursed, previous_disbursed),
            total_transactions=_delta(total_transactions, previous_total),
            active_anomalies=_delta(current_count, previous_count),
            flagged_volume_paise=_delta(current_flagged, previous_flagged),
            review_capacity=int(current_run.get('top_k', 0)) if current_run else 0,
            active_run_id=run_id,
            dataset_id=dataset_id,
            model_label={'if': 'IF', 'eif': 'EIF-lite', 'dif': 'DIF-lite'}.get(str(current_run.get('model')))
            if current_run
            else None,
            scored_at=current_run.get('created_at') if current_run else None,
            refreshed_at=datetime.now(UTC),
        )
        self.cache.set(cache_key, response.model_dump(mode='json'), self.settings.cache_ttl_seconds)
        return response

    def trend(self) -> TrendResponse:
        run_id = self.settings_repo.active_run_id()
        if not run_id:
            return TrendResponse(points=[], current_run_id=None, previous_run_id=None)
        current = self.models.get_run(run_id)
        previous = self.models.previous_run(run_id)
        current_map = self.anomalies.trend_by_month(run_id, current['dataset_id']) if current else {}
        previous_map = (
            self.anomalies.trend_by_month(previous['run_id'], previous['dataset_id']) if previous else {}
        )
        buckets = sorted(set(current_map) | set(previous_map))
        return TrendResponse(
            points=[
                TrendPoint(
                    bucket=bucket, current=current_map.get(bucket, 0), previous=previous_map.get(bucket, 0)
                )
                for bucket in buckets
            ],
            current_run_id=run_id,
            previous_run_id=previous['run_id'] if previous else None,
        )

    def breakdown(self, field: str, limit: int) -> list[AnalyticsBreakdownItem]:
        run_id = self.settings_repo.active_run_id()
        if not run_id:
            return []
        return [
            AnalyticsBreakdownItem(name=str(item['_id']), count=int(item['count']))
            for item in self.anomalies.breakdown(run_id, field, limit)
        ]
