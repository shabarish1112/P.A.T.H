"""Bounded, historical intelligence summaries derived from canonical records."""

from datetime import date
from typing import Any

from fastapi import HTTPException
from pymongo.database import Database

from app.government.history import historical_scope
from app.schemas.intelligence import FinancialFilters


def overview(
    db: Database[Any],
    dataset_id: str,
    kind: str,
    identity: str,
    as_of: date | None = None,
    known_as_of: date | None = None,
    financial_year: int | None = None,
    filters: FinancialFilters | None = None,
) -> dict[str, Any]:
    collections = {
        'contractors': 'contractors',
        'agencies': 'government_organizations',
        'departments': 'government_organizations',
        'projects': 'projects',
    }
    fields = {
        'contractors': 'contractor_id',
        'agencies': 'agency_id',
        'departments': 'department_id',
        'projects': 'project_id',
    }
    if kind not in collections:
        raise HTTPException(404, 'Unknown profile type')
    scope = historical_scope(as_of, known_as_of)
    row = db[f'ecosystem_{collections[kind]}'].find_one(
        {'dataset_id': dataset_id, 'id': identity} | scope, {'_id': 0, 'dataset_id': 0}
    )
    if not row:
        raise HTTPException(404, 'Entity unavailable at the selected date')
    if kind == 'contractors':
        version = db.ecosystem_contractor_versions.find_one(
            {'dataset_id': dataset_id, 'contractor_id': identity}
            | historical_scope(as_of or date(2026, 11, 26), known_as_of),
            {'_id': 0, 'dataset_id': 0},
            sort=[('effective_from', -1)],
        )
        if version:
            row = (
                {key: row[key] for key in ('id', 'name', 'establishment_date', 'entity_type') if key in row}
                | version
                | {'id': identity}
            )
    if kind == 'contractors':
        from app.government.lifecycle import latest_record

        state = latest_record(db, dataset_id, 'identity', identity, as_of, known_as_of)
        if state:
            row.update(state['payload'])
            row['lifecycle_version_id'] = state['id']
    query = {'dataset_id': dataset_id, fields[kind]: identity} | historical_scope(
        as_of, known_as_of, financial_year
    )

    counts = {
        collection: db[f'ecosystem_{collection}'].count_documents(query)
        for collection in (
            'contracts',
            'projects',
            'tender_bids',
            'invoices',
            'payments',
            'measurement_entries',
            'project_inspections',
            'contractor_financials',
            'contractor_credentials',
            'ownership_relationships',
            'contractor_events',
        )
    }
    from app.government.accounting import payment_analysis
    from app.government.finance import FinancialIntelligence

    filters = filters or FinancialFilters(as_of=as_of, known_as_of=known_as_of, financial_year=financial_year)
    if getattr(filters, fields[kind]) not in (None, identity):
        raise HTTPException(422, 'Profile identity conflicts with the shared financial scope')
    financial = FinancialIntelligence(
        db,
        filters.model_copy(
            update={
                'dataset_id': dataset_id,
                fields[kind]: identity,
                'group_by': 'state_id',
                'limit': 50,
                'after': None,
            }
        ),
    )
    awarded = financial.total('contracts') or 0
    certified = financial.total('measurements') or 0
    paid = financial.expenditure()['net_disbursements_paise']
    outstanding = payment_analysis(financial)['metrics'].get('outstanding_paise', 0)
    agency_count = len(db.ecosystem_contracts.distinct('agency_id', query))
    regional = [row | {'payments': row['records']} for row in financial.ranking()]
    return {
        'dataset_id': dataset_id,
        'entity': row,
        'as_of': as_of,
        'known_as_of': known_as_of,
        'counts': counts,
        'metrics': {
            'awarded_paise': awarded,
            'certified_paise': certified,
            'paid_paise': paid,
            'outstanding_paise': outstanding,
            'associated_agencies': agency_count,
        },
        'regions': regional,
        'geography_labels': {
            row['id']: row['name']
            for row in db.ecosystem_geographic_regions.find(
                {'dataset_id': dataset_id, 'entity_type': {'$in': ['state', 'union_territory']}}
                | historical_scope(as_of, known_as_of),
                {'_id': 0, 'id': 1, 'name': 1},
            ).limit(100)
        },
        'notice': 'Synthetic demonstration. Missing supporting records mean insufficient information.',
    }
