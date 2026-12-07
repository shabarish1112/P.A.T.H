from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.enums import ModelName, ReviewStatus, RiskLevel
from app.schemas.explanations import PaymentExplanation


class AnomalyResponse(BaseModel):
    explanation: PaymentExplanation | None = None
    id: str
    run_id: str
    transaction_id: str
    rank: int
    score: float
    risk: RiskLevel
    amount_paise: int
    agency: str
    scheme: str
    vendor: str
    district: str
    path_insight: dict[str, float | int | str]
    date: datetime | None = None
    review_status: str = 'Unreviewed'
    rank_percentile: float | None = None
    model_label: str | None = None
    scored_at: datetime | None = None
    evidence_classification: str = 'Statistical screening observation'


class AnomalyFilters(BaseModel):
    model_config = ConfigDict(extra='forbid')
    limit: int = Field(default=50, ge=1, le=5000)
    offset: int = Field(default=0, ge=0, le=4999)
    risk: RiskLevel | None = None
    model: ModelName | None = None
    run_id: str | None = Field(default=None, pattern=r'^[A-Za-z0-9._:-]{1,100}$')
    q: str = Field(default='', max_length=160)
    vendor: str = Field(default='', max_length=160)
    agency: str = Field(default='', max_length=120)
    scheme: str = Field(default='', max_length=160)
    district: str = Field(default='', max_length=120)
    date_from: date | None = None
    date_to: date | None = None
    min_amount: Decimal | None = Field(default=None, ge=0, le=Decimal('90000000000000'), decimal_places=2)
    max_amount: Decimal | None = Field(default=None, ge=0, le=Decimal('90000000000000'), decimal_places=2)
    review_status: ReviewStatus | Literal['Unreviewed'] | None = None
    sort: Literal['rank', 'score', 'amount', 'risk', 'date', 'transaction_id'] = 'rank'
    order: Literal['asc', 'desc'] = 'asc'

    @model_validator(mode='after')
    def ranges(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError('From date must not be later than To date')
        if self.min_amount is not None and self.max_amount is not None and self.min_amount > self.max_amount:
            raise ValueError('Minimum amount must not exceed maximum amount')
        return self


class AnomalyListResponse(BaseModel):
    items: list[AnomalyResponse]
    active_run_id: str | None
    total: int = 0
    dataset_id: str | None = None
    selected_run_id: str | None = None
    selected_model_label: str | None = None
    scored_at: datetime | None = None
    source_transactions: int | None = None
    review_capacity: int | None = None
    duplicate_alerts_suppressed: int = 0
    available_runs: list[dict[str, str | datetime | None]] = Field(default_factory=list)
