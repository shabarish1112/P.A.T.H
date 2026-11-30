"""Disk-backed integrity checks and staged MongoDB import for ecosystem datasets."""

import hashlib
import json
import sqlite3
import tempfile
import uuid
from pathlib import Path
from typing import Any

from pymongo.database import Database

from app.government.migration import EXTRA_COLLECTIONS
from app.government.simulation import COLLECTIONS

REFERENCES = {
    'contractor_id': 'contractors',
    'person_id': 'persons',
    'agency_id': 'government_organizations',
    'parent_department': 'government_organizations',
    'department_id': 'government_organizations',
    'scheme_id': 'government_schemes',
    'project_id': 'projects',
    'tender_id': 'tenders',
    'winning_bid_id': 'tender_bids',
    'contract_id': 'contracts',
    'invoice_id': 'invoices',
    'payment_id': 'payments',
    'budget_allocation_id': 'budget_allocations',
    'inspection_id': 'project_inspections',
    'measurement_id': 'measurement_entries',
    'transaction_id': 'financial_transactions',
    'registered_location_id': 'geographic_regions',
    'parent_geographic_id': 'geographic_regions',
    'location_id': 'geographic_regions',
    'state_id': 'geographic_regions',
    'district_id': 'geographic_regions',
}


def validate_directory(directory: Path) -> dict:
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    errors = []
    total = 0
    with tempfile.TemporaryDirectory() as temporary:
        conn = sqlite3.connect(str(Path(temporary) / 'validation.db'))
        try:
            conn.execute(
                'CREATE TABLE records (collection TEXT, id TEXT, day TEXT, payload TEXT, '
                'PRIMARY KEY(collection,id))'
            )
            for name, expected in manifest['collections'].items():
                if name not in COLLECTIONS + EXTRA_COLLECTIONS:
                    raise ValueError('Unknown collection')
                digest = hashlib.sha256()
                count = 0
                with (directory / f'{name}.jsonl').open('rb') as handle:
                    for line in handle:
                        digest.update(line)
                        row = json.loads(line)
                        if row.get('synthetic') is not True or row['effective_from'] > manifest['cutoff']:
                            errors.append(f'Invalid synthetic designation or cutoff: {row["id"]}')
                        try:
                            conn.execute(
                                'INSERT INTO records VALUES(?,?,?,?)',
                                (name, row['id'], row['effective_from'], line.decode()),
                            )
                        except sqlite3.IntegrityError:
                            errors.append(f'Duplicate: {row["id"]}')
                        count += 1
                if count != expected['count'] or digest.hexdigest() != expected['sha256']:
                    errors.append(f'Manifest mismatch: {name}')
                total += count
            conn.commit()
            for name, identity, day, payload in conn.execute('SELECT * FROM records'):
                row = json.loads(payload)
                for field, target in REFERENCES.items():
                    if field in row and row[field] is not None:
                        parent = conn.execute(
                            'SELECT day,payload FROM records WHERE collection=? AND id=?',
                            (target, row[field]),
                        ).fetchone()
                        if (
                            parent is None
                            or parent[0] > day
                            or (
                                json.loads(parent[1]).get('effective_to')
                                and json.loads(parent[1])['effective_to'] <= day
                                and target == 'geographic_regions'
                            )
                        ):
                            errors.append(f'Invalid reference: {identity}.{field}')
                if manifest.get('schema_version', 0) >= 3:
                    if name in (
                        'projects',
                        'tenders',
                        'contracts',
                        'invoices',
                        'payments',
                        'financial_transactions',
                    ) and not all(row.get(field) for field in ('state_id', 'district_id', 'location_id')):
                        errors.append(f'Missing applicable geography: {identity}')
                    if name == 'contractor_financials':
                        if (
                            row['government_revenue_paise'] + row['private_revenue_paise']
                            != row['revenue_paise']
                        ):
                            errors.append(f'Revenue components: {identity}')
                        if (
                            row['opening_receivables_paise']
                            + row['recognized_net_claims_paise']
                            - row['government_receipts_paise']
                            != row['receivables_paise']
                        ):
                            errors.append(f'Receivables continuity: {identity}')
                        if row['cash_paise'] + row['receivables_paise'] != row['assets_paise']:
                            errors.append(f'Asset composition: {identity}')
                    if name == 'tender_bids':
                        parent = conn.execute(
                            'SELECT payload FROM records WHERE collection=? AND id=?',
                            ('contractors', row['contractor_id']),
                        ).fetchone()
                        if (
                            parent
                            and row['current_state_id'] not in json.loads(parent[0])['operating_state_ids']
                        ):
                            errors.append(f'Bidder operating eligibility: {identity}')
                if name == 'invoices' and row['gross_paise'] - row['deductions_paise'] != row['net_paise']:
                    errors.append(f'Invoice arithmetic: {identity}')
                if name == 'contractor_financials' and (
                    row['assets_paise'] != row['liabilities_paise'] + row['equity_paise']
                    or row['revenue_paise'] - row['expenses_paise'] != row['profit_paise']
                ):
                    errors.append(f'Financial statement arithmetic: {identity}')
            versions: dict[str, dict[str, Any]] = {}
            for (payload,) in conn.execute(
                "SELECT payload FROM records WHERE collection='contractor_versions' ORDER BY day"
            ):
                version = json.loads(payload)
                previous = versions.get(version['contractor_id'])
                if previous and (
                    previous.get('effective_to') is None
                    or previous['effective_to'] > version['effective_from']
                ):
                    errors.append(f'Overlapping contractor versions: {version["contractor_id"]}')
                versions[version['contractor_id']] = version
            conn.execute(
                "CREATE TABLE allocations AS SELECT json_extract(payload,'$.payment_id') payment_id, "
                "json_extract(payload,'$.invoice_id') invoice_id, "
                "json_extract(payload,'$.amount_paise') amount "
                "FROM records WHERE collection='payment_allocations'"
            )
            for collection, field, value in [
                ('payments', 'payment_id', 'amount_paise'),
                ('invoices', 'invoice_id', 'net_paise'),
            ]:
                conn.execute(f'CREATE INDEX allocations_{field} ON allocations({field})')
                for identity, payload in conn.execute(
                    'SELECT id,payload FROM records WHERE collection=?', (collection,)
                ):
                    amount = conn.execute(
                        f'SELECT SUM(amount) FROM allocations WHERE {field}=?',  # noqa: S608 -- fixed field tuple
                        (identity,),  # noqa: S608 -- field from fixed tuple
                    ).fetchone()[0]
                    if amount != json.loads(payload)[value]:
                        errors.append(f'Allocation mismatch: {identity}')
        finally:
            conn.close()
    report = {
        'valid': not errors,
        'records': total,
        'error_count': len(errors),
        'errors': errors[:100],
        'scope': (
            'references, cutoff, duplicates, invoice/statement arithmetic, '
            'invoice/payment allocations, file hashes'
        ),
    }
    (directory / 'validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


def import_directory(db: Database[Any], directory: Path) -> str:
    report = validate_directory(directory)
    if not report['valid']:
        raise ValueError('Dataset validation failed; see validation.json')
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    dataset_id = str(uuid.uuid4())
    db.ecosystem_datasets.insert_one(
        {'id': dataset_id, 'status': 'importing', 'manifest': manifest, 'validation': report}
    )
    try:
        for name in manifest['collections']:
            collection = db[f'ecosystem_{name}']
            collection.create_index([('dataset_id', 1), ('id', 1)], unique=True)
            for field in (
                'contractor_id',
                'agency_id',
                'project_id',
                'contract_id',
                'invoice_id',
                'tender_id',
                'payment_id',
            ):
                collection.create_index([('dataset_id', 1), (field, 1), ('effective_from', 1), ('id', 1)])
            batch = []
            with (directory / f'{name}.jsonl').open(encoding='utf-8') as handle:
                for line in handle:
                    batch.append(json.loads(line) | {'dataset_id': dataset_id})
                    if len(batch) == 1000:
                        collection.insert_many(batch)
                        batch = []
            if batch:
                collection.insert_many(batch)
            if (
                collection.count_documents({'dataset_id': dataset_id})
                != manifest['collections'][name]['count']
            ):
                raise ValueError('Imported count mismatch')
        from app.government.active import activate, project_transactions

        project_transactions(db, dataset_id)
        db.ecosystem_datasets.update_one({'id': dataset_id}, {'$set': {'status': 'ready'}})
        activate(db, dataset_id)
        db.ecosystem_settings.update_one({'id': 'active'}, {'$set': {'dataset_id': dataset_id}}, upsert=True)
    except Exception:
        db.ecosystem_datasets.update_one({'id': dataset_id}, {'$set': {'status': 'failed'}})
        raise
    return dataset_id
