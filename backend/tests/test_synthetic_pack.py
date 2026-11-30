from __future__ import annotations

import csv
from collections import Counter
from datetime import date
from zipfile import ZipFile

import pytest

from app.services.dataset_service import validate_csv_rows
from scripts.generate_synthetic_pack import generate_pack


def read(path):
    with path.open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def test_pack_counts_relationships_labels_and_import(tmp_path):
    output = tmp_path / 'pack'
    manifest = generate_pack(output, transactions=500, vendors=50, agencies=50)
    payments = read(output / 'transactions.csv')
    vendors = read(output / 'vendors.csv')
    agencies = read(output / 'agencies.csv')
    labels = {row['transaction_id']: row for row in read(output / 'transaction_labels.csv')}
    assert len(payments) == len(labels) == manifest['transactions'] == 500
    assert len(vendors) == len(agencies) == 50
    vendor_ids = {row['vendor_id'] for row in vendors}
    agency_ids = {row['agency_id'] for row in agencies}
    assert {row['vendor_id'] for row in payments} == vendor_ids
    assert {row['agency_id'] for row in payments} == agency_ids
    assert min(Counter(row['vendor_id'] for row in payments).values()) >= 2
    assert min(Counter(row['agency_id'] for row in payments).values()) >= 2
    assert len({row['transaction_id'] for row in payments}) == 500
    assert 'is_simulated_fraud' not in payments[0]
    with (output / 'transactions.csv').open(encoding='utf-8') as handle:
        accepted, total, issues = validate_csv_rows(handle)
    assert len(accepted) == total == 500
    assert issues == []
    assert manifest['simulated_fraud_payments'] == sum(
        row['is_simulated_fraud'] == 'true' for row in labels.values()
    )
    by_id = {row['transaction_id']: row for row in payments}
    for payment in payments:
        label = labels[payment['transaction_id']]
        if label['scenario'] == 'duplicate_invoice':
            original = by_id[label['related_transaction_id']]
            assert payment['invoice_id'] == original['invoice_id']
            assert payment['amount'] == original['amount']
            assert payment['vendor_id'] == original['vendor_id']
        if label['scenario'] == 'paid_after_cancellation':
            assert date.fromisoformat(payment['cancelled_on']) < date.fromisoformat(payment['date'])
        if label['scenario'] == 'approved_large_payment':
            assert payment['amount'] == payment['approved_amount']
            assert label['is_simulated_fraud'] == 'false'
    for kind, key in [('vendor', 'vendor_id'), ('agency', 'agency_id')]:
        entity_labels = read(output / f'{kind}_labels.csv')
        assert len(entity_labels) == 50
        assert sum(int(row['transaction_count']) for row in entity_labels) == 500
        assert (
            sum(int(row['simulated_fraud_payment_count']) for row in entity_labels)
            == manifest['simulated_fraud_payments']
        )
        assert {row[key] for row in entity_labels} == {row[key] for row in payments}
    splits = read(output / 'temporal_splits.csv')
    dates = {
        split: [row['date'] for row in splits if row['split'] == split]
        for split in ('train', 'validation', 'test')
    }
    assert max(dates['train']) < min(dates['validation'])
    assert max(dates['validation']) < min(dates['test'])
    with ZipFile(output.with_suffix('.zip')) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == 9


def test_seed_reproduces_data_and_existing_files_are_preserved(tmp_path):
    first = generate_pack(tmp_path / 'first', 500, 50, 50, 42)
    second = generate_pack(tmp_path / 'second', 500, 50, 50, 42)
    assert first['files'] == second['files']
    with pytest.raises(FileExistsError):
        generate_pack(tmp_path / 'first', 500, 50, 50, 42)
    assert read(tmp_path / 'first' / 'transactions.csv')


def test_sparse_configuration_is_rejected_before_writing(tmp_path):
    with pytest.raises(ValueError, match='three transactions'):
        generate_pack(tmp_path / 'small', transactions=100, vendors=50, agencies=50)
    assert not (tmp_path / 'small').exists()
