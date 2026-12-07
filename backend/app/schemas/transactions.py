from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.enums import RiskLevel
from app.schemas.explanations import PaymentExplanation


class CsvTransactionRow(BaseModel):
    transaction_id: str = Field(pattern=r'^[A-Za-z0-9._:-]{1,64}$')
    date: datetime
    agency: str = Field(min_length=1, max_length=120)
    scheme: str = Field(min_length=1, max_length=160)
    vendor: str = Field(min_length=1, max_length=160)
    district: str = Field(min_length=1, max_length=120)
    amount: Decimal = Field(ge=0, le=Decimal('90000000000000'), decimal_places=2)
    sanctioned_amount: Decimal = Field(ge=0, le=Decimal('90000000000000'), decimal_places=2)
    payment_type: str = Field(default='Electronic', min_length=1, max_length=80)
    reversal_flag: bool = False
    cancelled_flag: bool = False
    injected_anomaly: bool | None = None

    @field_validator('agency', 'scheme', 'vendor', 'district', 'payment_type', mode='before')
    @classmethod
    def strip_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator('amount', 'sanctioned_amount')
    @classmethod
    def finite_money(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError('must be finite')
        return value


class SupervisedPrediction(BaseModel):
    score: float = Field(ge=0, le=1)
    threshold: float = Field(gt=0, lt=1)
    review_recommended: bool
    split: Literal['train', 'validation', 'test']
    notice: str
    signals: list[str] = Field(default_factory=list)


class TransactionResponse(BaseModel):
    id: str
    transaction_id: str
    date: datetime
    agency: str
    scheme: str
    vendor: str
    district: str
    amount_paise: int
    sanctioned_amount_paise: int
    payment_type: str
    reversal_flag: bool
    cancelled_flag: bool
    dataset_id: str
    contractor_id: str | None = None
    project_id: str | None = None
    agency_id: str | None = None
    invoice_id: str | None = None
    contract_id: str | None = None
    supervised_prediction: SupervisedPrediction | None = None


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    next_cursor: str | None = None
    estimated_total: int | None = None


class TransactionDetailResponse(TransactionResponse):
    run_id: str | None = None
    analysis_status: Literal['selected', 'not_selected', 'not_analyzed'] = 'not_analyzed'
    explanation: PaymentExplanation | None = None
    total_transactions: int | None = None
    review_actor_email: str | None = None
    review_changed_at: datetime | None = None
    review_note: str | None = None
    anomaly_score: float | None = None
    risk: RiskLevel | None = None
    rank: int | None = None
    review_status: str | None = None
    path_insight: dict[str, float | int | str] | None = None
