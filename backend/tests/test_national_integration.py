from datetime import date

import mongomock

from app.government.active import activate, selected_dataset
from app.government.migration import migrate_national
from app.government.profiles import overview
from app.government.simulation import simulate
from app.government.storage import import_directory, validate_directory


def test_national_vertical_slice(tmp_path):
    source = tmp_path / 'source'
    simulate(
        source,
        {
            'contractor_count': 72,
            'agency_count': 3,
            'project_target': 72,
            'bid_target': 144,
            'invoice_target': 144,
            'transaction_target': 288,
        },
    )
    national = tmp_path / 'national'
    migrate_national(source, national)
    report = validate_directory(national)
    assert report['valid'], report['errors'][:10]
    db = mongomock.MongoClient().national
    baseline = import_directory(db, source)
    dataset = import_directory(db, national)
    assert selected_dataset(db) == dataset
    assert db.transactions.count_documents({'dataset_id': dataset}) == 288
    assert (
        db.ecosystem_geographic_regions.count_documents({'dataset_id': dataset, 'source_type': 'synthetic'})
        >= 1000
    )
    result = overview(db, dataset, 'contractors', 'SYN-CON-0', date(2018, 3, 31), date(2018, 3, 31))
    assert result['entity']['version_number'] == 1
    early = overview(db, dataset, 'contractors', 'SYN-CON-0', date(2012, 3, 31), date(2012, 3, 31))
    assert 'PATH-GEO-24' not in early['geography_labels']
    current = overview(db, dataset, 'contractors', 'SYN-CON-0')
    assert current['entity']['version_number'] == 3
    assert current['metrics']['paid_paise'] == sum(
        row['amount_paise']
        for row in db.transactions.find({'dataset_id': dataset, 'contractor_id': 'SYN-CON-0'})
    )
    activate(db, baseline)
    assert selected_dataset(db) == baseline
    activate(db, dataset)
    assert selected_dataset(db) == dataset


def test_dataset_selection_uses_existing_audit_contract(client, db):
    from .conftest import create_user, login

    db.datasets.insert_one({'dataset_id': 'ready', 'status': 'ready'})
    create_user(db, 'selection-admin@example.com', 'admin')
    _, headers = login(client, 'selection-admin@example.com')
    response = client.post('/api/v1/ecosystem/selection/ready', headers=headers)
    assert response.status_code == 200
    audit = db.audit_logs.find_one({'action': 'dataset.activation_requested'})
    assert audit['expire_at'] > audit['created_at']
    create_user(db, 'selection-analyst@example.com', 'analyst')
    _, headers = login(client, 'selection-analyst@example.com')
    assert client.post('/api/v1/ecosystem/selection/ready', headers=headers).status_code == 403


def test_government_baseline_survives_legacy_deletion_and_retention(client, db):
    from datetime import UTC, datetime

    from app.db.mongo import apply_retention

    from .conftest import create_user, login

    dataset_id = 'a' * 32
    db.datasets.insert_one(
        {
            'dataset_id': dataset_id,
            'status': 'ready',
            'source_type': 'government_ecosystem',
            'created_at': datetime(1990, 1, 1, tzinfo=UTC),
        }
    )
    db.transactions.insert_one({'dataset_id': dataset_id, 'transaction_id': 'preserved'})
    create_user(db, 'preservation-admin@example.com', 'admin')
    _, headers = login(client, 'preservation-admin@example.com')
    assert client.delete(f'/api/datasets/{dataset_id}', headers=headers).status_code == 409
    apply_retention(db, 365)
    assert db.datasets.find_one({'dataset_id': dataset_id}) is not None
    assert db.transactions.count_documents({'dataset_id': dataset_id}) == 1
