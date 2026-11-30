"""Validated commands for append-only simulated governance workflows."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CaseStatus = Literal[
    'open',
    'assigned',
    'under_review',
    'response_requested',
    'response_received',
    'findings_recorded',
    'corrective_action',
    'resolved',
    'closed',
    'appealed',
    'reopened',
]
DocumentStatus = Literal[
    'draft', 'submitted', 'pending_verification', 'verified', 'rejected', 'superseded', 'expired', 'archived'
]
EntityType = Literal[
    'contractors',
    'agencies',
    'departments',
    'projects',
    'tenders',
    'bids',
    'contracts',
    'invoices',
    'payments',
    'transactions',
    'credentials',
    'financials',
    'measurements',
    'inspections',
    'cases',
]
DOCUMENT_CATEGORIES = frozenset(
    [
        'incorporation',
        'registration',
        'enlistment',
        'renewal',
        'classification',
        'ownership',
        'signatory',
        'technical_qualification',
        'equipment',
        'experience',
        'financial_statement',
        'solvency',
        'bank_guarantee',
        'performance_security',
        'invoice',
        'running_account_bill',
        'final_bill',
        'payment_authorization',
        'recovery_statement',
        'reconciliation',
        'tender_notice',
        'corrigendum',
        'bid',
        'technical_evaluation',
        'financial_evaluation',
        'award_decision',
        'acceptance',
        'work_order',
        'agreement',
        'amendment',
        'boq',
        'administrative_approval',
        'technical_sanction',
        'measurement',
        'inspection',
        'progress',
        'completion',
        'handover',
        'settlement',
        'audit_observation',
        'compliance_notice',
        'show_cause',
        'response',
        'investigation',
        'penalty',
        'recovery',
        'suspension',
        'appeal',
        'reinstatement',
        'case_closure',
    ]
)


class Command(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class CaseCreate(Command):
    contractor_id: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9._:-]+$')
    category: Literal[
        'audit_observation',
        'inspection',
        'compliance',
        'dispute',
        'arbitration',
        'recovery',
        'penalty',
        'suspension',
        'debarment',
        'appeal',
    ] = 'compliance'
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=10, max_length=4000)
    agency_id: str | None = Field(default=None, max_length=100)
    project_id: str | None = Field(default=None, max_length=100)
    contract_id: str | None = Field(default=None, max_length=100)
    invoice_ids: list[str] = Field(default_factory=list, max_length=20)
    transaction_ids: list[str] = Field(default_factory=list, max_length=20)
    evidence_ids: list[str] = Field(default_factory=list, max_length=20)
    exposure_paise: int = Field(default=0, ge=0, le=10**15)
    effective_date: date | None = None


class CaseTransition(Command):
    expected_revision: int = Field(ge=1)
    to_status: CaseStatus
    note: str = Field(min_length=3, max_length=2000)
    assigned_to: str | None = Field(default=None, max_length=100)
    response: str | None = Field(default=None, max_length=4000)
    finding_type: Literal['observation', 'allegation', 'confirmed_finding', 'exonerated'] | None = None
    recovery_paise: int | None = Field(default=None, ge=0, le=10**15)
    effective_date: date | None = None


class DocumentCreate(Command):
    entity_type: EntityType
    entity_id: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9._:-]+$')
    category: str = Field(max_length=80)
    title: str = Field(min_length=3, max_length=180)
    body: str = Field(min_length=3, max_length=20000)
    access_classification: Literal['public', 'internal', 'restricted'] = 'public'
    issue_date: date
    expiration_date: date | None = None

    @field_validator('category')
    @classmethod
    def known_category(cls, value: str) -> str:
        if value not in DOCUMENT_CATEGORIES:
            raise ValueError('Unsupported synthetic document category')
        return value


class DocumentTransition(Command):
    expected_revision: int = Field(ge=1)
    to_status: DocumentStatus
    note: str = Field(min_length=3, max_length=2000)
    corrected_body: str | None = Field(default=None, min_length=3, max_length=20000)
    effective_date: date | None = None
