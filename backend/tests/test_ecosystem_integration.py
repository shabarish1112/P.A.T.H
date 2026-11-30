import json

from app.government.simulation import simulate
from app.government.storage import import_directory, validate_directory

from .conftest import create_user, login


def test_ecosystem_import_and_investigation(tmp_path, db, client):
    directory = tmp_path / 'sample'
    config = {
        'contractor_count': 4,
        'agency_count': 2,
        'project_target': 4,
        'bid_target': 12,
        'invoice_target': 8,
        'transaction_target': 20,
        'anomalous_transaction_prevalence': 0.1,
    }
    first = simulate(directory, config)
    second = simulate(tmp_path / 'repeat', config)
    assert first['collections'] == second['collections']
    assert validate_directory(directory)['valid']
    dataset = import_directory(db, directory)
    assert client.get('/api/v1/ecosystem/contractors').status_code == 401
    create_user(db, 'ecosystem@example.com', 'analyst')
    _, headers = login(client, 'ecosystem@example.com')
    records = client.get('/api/v1/ecosystem/transactions?limit=2', headers=headers).json()
    assert len(records['items']) == 2
    assert records['next_cursor']
    row = records['items'][0]
    for kind, field in [
        ('invoices', 'invoice_id'),
        ('contracts', 'contract_id'),
        ('projects', 'project_id'),
        ('contractors', 'contractor_id'),
        ('agencies', 'agency_id'),
    ]:
        assert client.get(f'/api/v1/ecosystem/{kind}/{row[field]}', headers=headers).status_code == 200
    assert client.get('/api/v1/ecosystem/anomaly_ground_truth', headers=headers).status_code == 404
    search = client.get('/api/v1/ecosystem/search/all?q=SYN-CON', headers=headers)
    assert search.status_code == 200
    assert len(search.json()['groups']['contractors']['items']) == 4
    assert 'anomaly_ground_truth' not in search.json()['groups']
    assert (
        client.get('/api/v1/ecosystem/contractors/SYN-CON-0?as_of=1900-01-01', headers=headers).status_code
        == 404
    )
    assert db.ecosystem_settings.find_one({'id': 'active'})['dataset_id'] == dataset
    invoice = directory / 'invoices.jsonl'
    rows = invoice.read_text().splitlines()
    broken = json.loads(rows[0])
    broken['net_paise'] += 1
    rows[0] = json.dumps(broken)
    invoice.write_text('\n'.join(rows) + '\n')
    assert not validate_directory(directory)['valid']
    assert db.ecosystem_settings.find_one({'id': 'active'})['dataset_id'] == dataset
