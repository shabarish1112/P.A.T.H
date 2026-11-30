"""Canonical analytical scope. Unknown filters are rejected rather than ignored."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[str, Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9._:-]+$')]
TextFilter = Annotated[str, Field(min_length=1, max_length=80)]


class FinancialFilters(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    dataset_id: Identifier | None = None
    financial_year: int | None = Field(None, ge=1900, le=9997)
    calendar_year: int | None = Field(None, ge=1900, le=9997)
    quarter: int | None = Field(None, ge=1, le=4)
    month: int | None = Field(None, ge=1, le=12)
    date_from: date | None = None
    date_to: date | None = None
    as_of: date | None = None
    known_as_of: date | None = None
    geography_basis: Literal['historical_project', 'current_project'] = 'historical_project'
    state_id: Identifier | None = None
    district_id: Identifier | None = None
    location_id: Identifier | None = None
    rural_urban: Literal['urban', 'rural'] | None = None
    government_level: TextFilter | None = None
    department_id: Identifier | None = None
    agency_id: Identifier | None = None
    scheme_id: Identifier | None = None
    sector: TextFilter | None = None
    contractor_category: TextFilter | None = None
    contractor_classification: TextFilter | None = None
    registration_status: TextFilter | None = None
    compliance_status: TextFilter | None = None
    contractor_id: Identifier | None = None
    project_id: Identifier | None = None
    project_status: TextFilter | None = None
    contract_id: Identifier | None = None
    contract_status: TextFilter | None = None
    transaction_type: TextFilter | None = None
    payment_status: TextFilter | None = None
    amount_min: int | None = Field(None, ge=0, le=10**15)
    amount_max: int | None = Field(None, ge=0, le=10**15)
    group_by: Literal[
        'state_id',
        'district_id',
        'location_id',
        'department_id',
        'agency_id',
        'scheme_id',
        'sector',
        'contractor_id',
        'project_id',
        'rural_urban',
        'month',
        'financial_year',
    ] = 'state_id'
    limit: int = Field(25, ge=1, le=100)
    after: Identifier | None = None

    @model_validator(mode='after')
    def consistent_scope(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError('date_from must precede date_to')
        if self.amount_min is not None and self.amount_max is not None and self.amount_min > self.amount_max:
            raise ValueError('amount_min must not exceed amount_max')
        if (self.month or self.quarter) and not (self.calendar_year or self.financial_year):
            raise ValueError('Month and quarter require an explicit year')
        if self.month and self.quarter and (self.month - 1) // 3 + 1 != self.quarter:
            raise ValueError('Month does not belong to the selected calendar quarter')
        return self


class SnapshotRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    entity_type: Literal['transactions', 'contractors', 'projects', 'agencies']
    entity_id: Identifier
    observation_date: date
    known_as_of: date


class ExceptionReview(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    expected_revision: int = Field(ge=1)
    status: Literal['under_review', 'resolved', 'accepted_limitation']
    note: str = Field(min_length=10, max_length=2000)


RISK_WEIGHTS = {
    'financial_behavior': 20,
    'procurement_behavior': 15,
    'project_execution': 15,
    'contractor_capacity': 10,
    'payment_reconciliation': 15,
    'compliance_history': 10,
    'ownership_relationships': 5,
    'agency_concentration': 10,
}


class RiskRules(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: Identifier
    effective_from: date
    expected_revision: int = Field(ge=0)
    unpaid_share: float = Field(default=0.25, ge=0, le=1)
    top_one_share: float = Field(default=0.5, ge=0, le=1)
    weights: dict[str, int] = Field(default_factory=lambda: dict(RISK_WEIGHTS))

    @model_validator(mode='after')
    def valid_weights(self) -> Self:
        if set(self.weights) != set(RISK_WEIGHTS) or any(value < 0 for value in self.weights.values()):
            raise ValueError('Provide nonnegative weights for exactly the eight research dimensions')
        if sum(self.weights.values()) != 100:
            raise ValueError('Research weights must sum to 100')
        return self
