from __future__ import annotations

import io
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from fastapi import HTTPException, UploadFile

from app.repositories.datasets import DatasetRepository
from app.repositories.leases import LeaseRepository
from app.services.bundle_service import FILES, parse_files, unpack, validate_relationships
from scripts.generate_synthetic_pack import generate_pack

from .conftest import create_user, login


@pytest.fixture
def pack(tmp_path):
    folder = tmp_path / 'pack'
    generate_pack(folder, transactions=1000, vendors=50, agencies=50)
    return folder


@pytest.fixture
def admin(client, db):
    create_user(db, 'pack-admin@example.com', 'admin')
    _, headers = login(client, 'pack-admin@example.com')
    return headers


def zip_files(contents):
    handle = io.BytesIO()
    with ZipFile(handle, 'w', ZIP_DEFLATED) as archive:
        for name, content in contents.items():
            archive.writestr(name, content)
    return handle.getvalue()


def upload(client, headers, pack, replace=False):
    return client.post(
        f'/api/datasets/bundle?confirm_replace={str(replace).lower()}',
        headers=headers,
        files=[('files', ('pack.zip', pack.with_suffix('.zip').read_bytes(), 'application/zip'))],
    )


def test_zip_import_trains_scores_persists_every_file_and_profiles(client, db, admin, pack):
    response = upload(client, admin, pack)
    assert response.status_code == 201, response.text
    body = response.json()
    dataset_id = body['dataset_id']
    assert (body['transactions'], body['vendors'], body['agencies']) == (1000, 50, 50)
    assert len(body['files']) == 7
    job = client.get('/api/models/jobs/' + body['analysis_job']['job_id'], headers=admin).json()
    assert job['status'] == 'completed'
    assert set(job['model_runs']) == {'if', 'eif', 'dif'}
    assert db.transactions.count_documents({'dataset_id': dataset_id}) == 1000
    assert db.entity_masters.count_documents({'dataset_id': dataset_id}) == 100
    for name in FILES:
        recovered = b''.join(
            chunk['content']
            for chunk in db.bundle_chunks.find({'dataset_id': dataset_id, 'filename': name}).sort('offset', 1)
        )
        assert recovered == (pack / name).read_bytes()
    model = db.supervised_models.find_one({'dataset_id': dataset_id})
    assert model['evaluation']['splits']['test']['records'] > 100
    evaluation = client.get('/api/models/supervised/evaluation', headers=admin).json()
    assert evaluation['source'] == 'active_bundle'
    assert evaluation['dataset_id'] == dataset_id
    payments = client.get('/api/models/supervised/payments?review_only=false', headers=admin).json()
    assert payments['total'] == 1000
    assert len(payments['items']) == 25
    payment = payments['items'][0]
    detail = client.get('/api/transactions/' + payment['transaction_id'], headers=admin).json()
    assert detail['supervised_prediction'] == payment['supervised_prediction']
    profile = client.get(
        '/api/profiles/vendors/detail', params={'name': payment['vendor']}, headers=admin
    ).json()
    assert profile['master']['vendor_name'] == payment['vendor']
    assert profile['prediction_summary']['payment_count'] == profile['summary']['transaction_count']
    assert 'entity fraud probability' in profile['prediction_summary']['notice']
    assert client.get('/api/models/supervised/payments?offset=-1', headers=admin).status_code == 422
    # Stale predictions cannot attach to a different active dataset.
    db.settings.update_one({'_id': 'active_dataset_id'}, {'$set': {'value': 'other'}})
    assert client.get('/api/models/supervised/payments', headers=admin).json()['total'] == 0
    DatasetRepository(db).delete(dataset_id)
    assert db.entity_masters.count_documents({}) == 0
    assert db.bundle_chunks.count_documents({}) == 0
    assert db.supervised_models.count_documents({}) == 0


def test_seven_csvs_and_replacement_confirmation(client, db, admin, pack):
    db.settings.insert_one({'_id': 'active_dataset_id', 'value': 'previous'})
    assert upload(client, admin, pack).status_code == 409
    files = [('files', (name, (pack / name).read_bytes(), 'text/csv')) for name in FILES]
    result = client.post('/api/datasets/bundle?confirm_replace=true', headers=admin, files=files)
    assert result.status_code == 201, result.text
    assert db.settings.find_one({'_id': 'active_dataset_id'})['value'] == result.json()['dataset_id']
    assert db.locks.count_documents({}) == 0


def test_import_permissions_and_model_lock(client, db, admin, pack):
    assert upload(client, {}, pack).status_code == 401
    create_user(db, 'reader-pack@example.com', 'analyst')
    _, headers = login(client, 'reader-pack@example.com')
    assert upload(client, headers, pack).status_code == 403
    assert LeaseRepository(db).acquire('model_run', 'other', 3600)
    assert upload(client, admin, pack).status_code == 409
    assert db.locks.find_one({'_id': 'dataset_activation'}) is None


def test_broken_foreign_keys_or_labels_never_change_active_dataset(client, db, admin, pack):
    contents = {name: (pack / name).read_bytes() for name in FILES}
    contents['vendors.csv'] = contents['vendors.csv'].replace(
        b'Synthetic Vendor 00001', b'Wrong Vendor 00001'
    )
    db.settings.insert_one({'_id': 'active_dataset_id', 'value': 'previous'})
    response = client.post(
        '/api/datasets/bundle?confirm_replace=true',
        headers=admin,
        files=[('files', ('pack.zip', zip_files(contents), 'application/zip'))],
    )
    assert response.status_code == 422
    assert db.settings.find_one({'_id': 'active_dataset_id'})['value'] == 'previous'
    assert db.transactions.count_documents({}) == 0
    assert db.supervised_models.count_documents({}) == 0
    assert db.locks.count_documents({}) == 0


def test_partial_database_write_rolls_back(client, db, admin, pack, monkeypatch):
    db.settings.insert_one({'_id': 'active_dataset_id', 'value': 'previous'})

    def fail(*args, **kwargs):
        raise RuntimeError('test write failure')

    monkeypatch.setattr(db.entity_masters, 'insert_many', fail)
    with pytest.raises(RuntimeError, match='test write failure'):
        upload(client, admin, pack, replace=True)
    for name in ('transactions', 'datasets', 'bundle_chunks', 'supervised_models', 'entity_masters'):
        assert db[name].count_documents({}) == 0
    assert db.settings.find_one({'_id': 'active_dataset_id'})['value'] == 'previous'
    assert db.locks.count_documents({}) == 0


@pytest.mark.parametrize(
    'contents', [{}, {'../transactions.csv': b'unsafe'}, {'transactions.csv': b'incomplete'}]
)
def test_reject_incomplete_and_unsafe_archives(contents):
    file = UploadFile(io.BytesIO(zip_files(contents)), filename='pack.zip')
    with pytest.raises(ValueError):
        unpack([file], 1024 * 1024)


def test_size_limits_csv_shape_and_entity_label_reconciliation(pack):
    with pytest.raises(HTTPException) as error:
        unpack([UploadFile(io.BytesIO(b'1' * 100), filename='pack.zip')], 50)
    assert error.value.status_code == 413
    with pytest.raises(ValueError, match='duplicate CSV'):
        parse_files({'bad.csv': b'a,a\n1,2\n'}, 1000)
    data = parse_files({name: (pack / name).read_bytes() for name in FILES}, 1000)
    data['vendor_labels.csv'][0]['transaction_count'] = '999999'
    with pytest.raises(ValueError, match='reconcile'):
        validate_relationships(data)
    with pytest.raises(ValueError, match='unsupported ZIP'):
        unpack([UploadFile(io.BytesIO(b'bad'), filename='pack.zip')], 1000)


def test_hosted_pack_training_is_rejected_before_any_dataset_write(client, db, admin, pack, monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    response = upload(client, admin, pack)
    assert response.status_code == 409
    assert db.datasets.count_documents({}) == 0
    assert db.jobs.count_documents({}) == 0
