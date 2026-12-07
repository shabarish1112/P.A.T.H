"""Canonical dataset activation and legacy transaction read-model projection."""

from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from pymongo.database import Database


def selected_dataset(db: Database[Any]) -> str | None:
    selected = db.settings.find_one({'_id': 'active_dataset_id'})
    if selected and selected.get('value'):
        return selected['value']
    fallback = db.ecosystem_settings.find_one({'id': 'active'})
    return fallback['dataset_id'] if fallback else None


def activate(db: Database[Any], dataset_id: str) -> dict[str, Any]:
    legacy = db.datasets.find_one({'dataset_id': dataset_id})
    ecosystem = db.ecosystem_datasets.find_one({'id': dataset_id, 'status': 'ready'})
    if not legacy or legacy.get('status') not in ('ready', 'active'):
        raise HTTPException(409, 'Dataset read model is not ready')
    if legacy.get('source_type') == 'government_ecosystem' and not ecosystem:
        raise HTTPException(409, 'Ecosystem validation is not complete')
    previous = selected_dataset(db)
    from app.repositories.models import ModelRepository

    models = ModelRepository(db)
    current = db.settings.find_one({'_id': 'active_run_id'})
    run_id = current.get('value') if current else None
    if not run_id or not models.published_run(dataset_id, run_id):
        runs = models.published_runs(dataset_id)
        chosen = next((run for run in runs if run.get('model') == 'if'), runs[0] if runs else None)
        run_id = chosen['run_id'] if chosen else None
    db.settings.update_one({'_id': 'active_dataset_id'}, {'$set': {'value': dataset_id}}, upsert=True)
    db.settings.update_one({'_id': 'active_run_id'}, {'$set': {'value': run_id}}, upsert=True)
    return {'dataset_id': dataset_id, 'previous_dataset_id': previous, 'active_run_id': run_id}


def project_transactions(db: Database[Any], dataset_id: str) -> int:
    contractors = {row['id']: row for row in db.ecosystem_contractors.find({'dataset_id': dataset_id})}
    projects = {row['id']: row for row in db.ecosystem_projects.find({'dataset_id': dataset_id})}
    agencies = {
        row['id']: row for row in db.ecosystem_government_organizations.find({'dataset_id': dataset_id})
    }
    regions = {row['id']: row for row in db.ecosystem_geographic_regions.find({'dataset_id': dataset_id})}
    db.transactions.create_index([('dataset_id', 1), ('transaction_id', 1)], unique=True)
    db.transactions.create_index([('dataset_id', 1), ('_id', 1)])
    db.transactions.create_index([('dataset_id', 1), ('vendor', 1), ('date', 1)])
    db.transactions.create_index([('dataset_id', 1), ('agency', 1), ('date', 1)])
    db.transactions.create_index([('dataset_id', 1), ('scheme', 1), ('date', 1)])
    batch = []
    count = 0
    for row in db.ecosystem_financial_transactions.find({'dataset_id': dataset_id}).batch_size(1000):
        project = projects[row['project_id']]
        vendor = contractors[row['contractor_id']]['name']
        agency = agencies[row['agency_id']]['name']
        doc = {
            'dataset_id': dataset_id,
            'transaction_id': row['id'],
            'date': datetime.fromisoformat(row['effective_from']).replace(tzinfo=UTC),
            'agency': agency,
            'vendor': vendor,
            'scheme': project.get('scheme_id', 'Synthetic programme'),
            'district': regions.get(row.get('district_id'), {}).get('name', 'Synthetic district unspecified'),
            'amount_paise': row['amount_paise'],
            'sanctioned_amount_paise': project['sanctioned_paise'],
            'payment_type': 'Electronic',
            'reversal_flag': False,
            'cancelled_flag': False,
            'search_key': row['id'].lower(),
            'contractor_id': row['contractor_id'],
            'project_id': row['project_id'],
            'state_id': row.get('state_id'),
            'invoice_id': row.get('invoice_id'),
            'synthetic': True,
        }
        batch.append(doc)
        count += 1
        if len(batch) == 1000:
            db.transactions.insert_many(batch)
            batch = []
    if batch:
        db.transactions.insert_many(batch)
    db.datasets.insert_one(
        {
            'dataset_id': dataset_id,
            'filename': 'Government ecosystem',
            'row_count': count,
            'created_at': datetime.now(UTC),
            'created_by': 'synthetic-migration',
            'status': 'ready',
            'source_type': 'government_ecosystem',
        }
    )
    return count
