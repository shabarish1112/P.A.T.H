"""Resource-bounded research jobs; no arbitrary artifact paths or executable uploads."""

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Grain = Literal[
    'transactions', 'invoices', 'contracts', 'contractors', 'projects', 'agencies', 'relationships'
]
Algorithm = Literal['if', 'eif', 'dif', 'statistical']


def default_algorithms() -> list[Algorithm]:
    return ['if', 'eif', 'dif', 'statistical']


class ResearchRun(BaseModel):
    model_config = ConfigDict(extra='forbid')
    entity_type: Grain = 'transactions'
    algorithms: list[Algorithm] = Field(default_factory=default_algorithms, min_length=1, max_length=4)
    train_through: date = date(2021, 3, 31)
    validation_through: date = date(2023, 3, 31)
    test_through: date = date(2026, 11, 26)
    max_rows: int = Field(default=900, ge=30, le=200000)
    n_estimators: int = Field(default=32, ge=8, le=256)
    max_samples: int = Field(default=128, ge=8, le=1024)
    max_features: float = Field(default=1, gt=0, le=1)
    seed: int = Field(default=42, ge=0, le=2147483647)
    extension_level: int | None = Field(default=None, ge=0, le=100)
    representations: int = Field(default=4, ge=2, le=16)
    representation_dim: int = Field(default=12, ge=2, le=64)
    hidden_dim: int = Field(default=32, ge=4, le=256)
    threshold_percentile: float = Field(default=95, ge=50, lt=100)
    top_k: int = Field(default=20, ge=1, le=500)

    @model_validator(mode='after')
    def chronology(self) -> Self:
        if not self.train_through < self.validation_through < self.test_through <= date.today():
            raise ValueError('Require training < validation < test cutoff <= today')
        if len(set(self.algorithms)) != len(self.algorithms):
            raise ValueError('Algorithms must be unique')
        return self


class ThresholdChange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_revision: int = Field(ge=0)
    percentile: float = Field(ge=50, lt=100)
    apply: bool = False
    reason: str = Field(min_length=10, max_length=1000)


class AlertReview(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_revision: int = Field(ge=0)
    status: Literal[
        'assigned',
        'under_review',
        'requires_evidence',
        'legitimate_unusual',
        'data_inconsistency',
        'escalated',
        'resolved',
        'closed',
    ]
    note: str = Field(min_length=10, max_length=2000)
    assignee_id: str | None = Field(default=None, max_length=100)
