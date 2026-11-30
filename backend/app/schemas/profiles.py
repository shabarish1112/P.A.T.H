from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

EntityKind = Literal['vendors', 'agencies']


class EntitySummary(BaseModel):
    name: str
    transaction_count: int
    total_paise: int
    average_paise: float
    first_payment: datetime
    last_payment: datetime


class ProfileList(BaseModel):
    dataset_id: str | None
    items: list[EntitySummary]
    next_cursor: str | None = None


class ProfilePayment(BaseModel):
    transaction_id: str
    amount_paise: int
    date: datetime | None = None
    agency: str
    vendor: str
    risk: str | None = None


class MonthlyPayments(BaseModel):
    month: str
    count: int
    total_paise: int


class EntityProfile(BaseModel):
    dataset_id: str
    run_id: str | None
    entity_id: str
    kind: EntityKind
    summary: EntitySummary
    selected_alerts: int
    critical_alerts: int
    selected_alert_rate: float | None
    history: list[MonthlyPayments]
    recent_payments: list[ProfilePayment]
    alerts: list[ProfilePayment]
    scope_note: str
    master: dict[str, str] | None = None
    prediction_summary: dict[str, float | int | str] | None = None


class AssistantRequest(BaseModel):
    dataset_id: str = Field(min_length=1, max_length=128)
    scope: Literal['transaction', 'vendors', 'agencies']
    name: str = Field(min_length=1, max_length=160)
    focus: Literal['overview', 'history', 'checks'] = 'overview'


class EvidenceFact(BaseModel):
    id: str
    text: str
    transaction_id: str | None = None


class AssistantAnswer(BaseModel):
    mode: Literal['ollama', 'deterministic']
    notice: str
    dataset_id: str
    facts: list[EvidenceFact]
    checks: list[str]
