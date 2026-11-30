"""Strict investigation commands; amounts are integer paise, never scores."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Identity = Annotated[str, Field(min_length=1, max_length=150, pattern=r'^[A-Za-z0-9._:-]+$')]
Money = Annotated[int, Field(ge=0, le=10**15, strict=True)]
Specialty = Literal[
    'director',
    'senior_investigator',
    'financial_analyst',
    'government_auditor',
    'evidence_officer',
    'department_reviewer',
    'research_analyst',
    'read_only',
]
Category = Literal[
    'financial_discrepancy',
    'duplicate_payment',
    'invoice_inconsistency',
    'procurement_inconsistency',
    'contractor_eligibility',
    'contract_execution',
    'budget_inconsistency',
    'project_measurement',
    'compliance_observation',
    'approval_authority',
    'unusual_expenditure',
    'relationship_observation',
    'multi_entity',
    'manual_audit_referral',
    'other_documented',
]


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Grant(Strict):
    user_id: Identity
    roles: list[Specialty] = Field(max_length=8)
    departments: list[Identity] = Field(default_factory=list, max_length=50)
    expected_revision: int = Field(default=0, ge=0)


class LifecyclePolicy(Strict):
    expected_revision: int = Field(ge=0)
    transitions: dict[str, list[str]]
    reason: str = Field(min_length=10, max_length=2000)


class Source(Strict):
    kind: Identity
    id: Identity
    revision: int | None = Field(default=None, ge=1)


class InvestigationCreate(Strict):
    title: str = Field(min_length=5, max_length=180)
    category: Category
    description: str = Field(min_length=10, max_length=4000)
    initiation_source: Literal[
        'manual_audit',
        'agency_referral',
        'financial_rule',
        'reconciliation',
        'compliance',
        'project',
        'procurement',
        'reviewed_alert',
        'experimental_research',
    ] = 'manual_audit'
    reporting_authority: str = Field(min_length=3, max_length=180)
    priority: Literal['low', 'normal', 'high', 'urgent'] = 'normal'
    department_id: Identity
    state_id: Identity | None = None
    district_id: Identity | None = None
    sources: list[Source] = Field(default_factory=list, max_length=30)
    related_case_id: Identity | None = None
    correlation_reason: str = Field(default='', max_length=1000)


class CaseCommand(Strict):
    expected_revision: int = Field(ge=1)
    action: Literal[
        'assign',
        'transition',
        'entity',
        'evidence',
        'evidence_event',
        'task',
        'task_status',
        'note',
        'response_request',
        'response',
        'response_review',
        'finding',
        'finding_review',
        'exposure',
        'recovery',
        'recovery_adjustment',
        'settlement',
        'link_case',
        'graph_view',
    ]
    reason: str = Field(min_length=10, max_length=4000)
    item_id: Identity | None = None
    finding_id: Identity | None = None
    status: str = Field(default='', max_length=80)
    title: str = Field(default='', max_length=180)
    priority: Literal['low', 'normal', 'high', 'urgent'] = 'normal'
    user_id: Identity | None = None
    supervisor_id: Identity | None = None
    source: Source | None = None
    evidence_ids: list[Identity] = Field(default_factory=list, max_length=50)
    contradictory_evidence: list[Identity] = Field(default_factory=list, max_length=50)
    due_date: date | None = None
    amount_paise: Money | None = None
    exposure_kind: (
        Literal['estimated', 'under_investigation', 'verified_discrepancy', 'established_loss'] | None
    ) = None
    financial_key: Identity | None = None
    policy: str = Field(default='', max_length=1000)
    limitations: str = Field(default='', max_length=2000)
    explanation: str = Field(default='', max_length=4000)
    recommendation: str = Field(default='', max_length=2000)
    classification: Literal['internal', 'restricted'] = 'internal'
    relation: Literal['subject', 'context', 'supporting', 'contradictory'] = 'context'
    as_of: date | None = None
    relationship_types: list[str] = Field(default_factory=list, max_length=10)
    hidden_nodes: list[Identity] = Field(default_factory=list, max_length=100)
