from datetime import date

import numpy as np
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.government.accounting import ageing_bucket, concentration, financial_ratios, invoice_balance
from app.government.features import FEATURE_NAMES, FEATURE_VERSION, feature_snapshot, model_matrix
from app.government.finance import FinancialIntelligence, metric_registry, ratio
from app.schemas.intelligence import FinancialFilters, SnapshotRequest


def accounting_fixture(db):
    db.settings.insert_one({'_id': 'active_dataset_id', 'value': 'one'})
    db.ecosystem_datasets.insert_one({'id': 'one', 'status': 'ready'})
    db.ecosystem_projects.insert_one(
        {
            'dataset_id': 'one',
            'id': 'P1',
            'sector': 'health',
            'scheme_id': 'S1',
            'contractor_id': 'C1',
            'effective_from': '2020-01-01',
            'state_id': 'STATE1',
            'status': 'active',
        }
    )
    # Independently expected cash: 10000 + 5000 - 1000 - 500 - 500 = 13000.
    for index, (kind, amount, status) in enumerate(
        [
            ('final_expenditure', 10000, 'settled'),
            ('external_payment', 5000, 'settled'),
            ('refund', 1000, 'settled'),
            ('recovery', 500, 'settled'),
            ('reversal', -500, 'settled'),
            ('internal_transfer', 99999, 'settled'),
            ('final_expenditure', 7777, 'failed'),
        ]
    ):
        row = {
            'dataset_id': 'one',
            'id': f'T{index}',
            'payment_id': f'PAY{index}',
            'project_id': 'P1',
            'contractor_id': 'C1',
            'agency_id': 'A1',
            'department_id': 'D1',
            'state_id': 'STATE1',
            'effective_from': '2024-04-10',
            'recorded_at': '2024-04-10',
            'amount_paise': amount,
            'transaction_type': kind,
            'financial_year': '2024-25',
        }
        db.ecosystem_financial_transactions.insert_one(row)
        db.ecosystem_payments.insert_one(row | {'id': f'PAY{index}', 'status': status})
    db.ecosystem_budget_allocations.insert_one(
        {
            'dataset_id': 'one',
            'id': 'B1',
            'project_id': 'P1',
            'effective_from': '2024-04-01',
            'recorded_at': '2024-04-01',
            'amount_paise': 20000,
        }
    )
    db.ecosystem_invoices.insert_one(
        {
            'dataset_id': 'one',
            'id': 'INV1',
            'project_id': 'P1',
            'contractor_id': 'C1',
            'agency_id': 'A1',
            'state_id': 'STATE1',
            'effective_from': '2024-04-01',
            'recorded_at': '2024-04-01',
            'gross_paise': 10000,
            'deductions_paise': 1000,
            'net_paise': 9000,
        }
    )
    db.ecosystem_payment_allocations.insert_one(
        {
            'dataset_id': 'one',
            'id': 'AL1',
            'invoice_id': 'INV1',
            'payment_id': 'PAY0',
            'effective_from': '2024-04-10',
            'recorded_at': '2024-04-10',
            'amount_paise': 3000,
        }
    )
    db.ecosystem_contracts.insert_one(
        {
            'dataset_id': 'one',
            'id': 'CON1',
            'project_id': 'P1',
            'contractor_id': 'C1',
            'agency_id': 'A1',
            'effective_from': '2024-04-01',
            'recorded_at': '2024-04-01',
            'approved_paise': 18000,
            'status': 'active',
            'tender_id': 'TND1',
        }
    )
    db.ecosystem_tenders.insert_one(
        {
            'dataset_id': 'one',
            'id': 'TND1',
            'project_id': 'P1',
            'effective_from': '2024-04-01',
            'recorded_at': '2024-04-01',
        }
    )
    db.ecosystem_tender_bids.insert_one(
        {
            'dataset_id': 'one',
            'id': 'BID1',
            'tender_id': 'TND1',
            'project_id': 'P1',
            'contractor_id': 'C1',
            'status': 'awarded',
            'effective_from': '2024-04-01',
            'recorded_at': '2024-04-01',
        }
    )
    db.ecosystem_contractors.insert_one(
        {
            'dataset_id': 'one',
            'id': 'C1',
            'entity_type': 'synthetic_company',
            'effective_from': '2020-01-01',
            'recorded_at': '2020-01-01',
        }
    )
    db.ecosystem_contractor_financials.insert_one(
        {
            'dataset_id': 'one',
            'id': 'FIN1',
            'contractor_id': 'C1',
            'effective_from': '2024-03-31',
            'recorded_at': '2024-03-31',
            'assets_paise': 300,
            'equity_paise': 200,
            'liabilities_paise': 100,
            'revenue_paise': 100,
            'expenses_paise': 80,
            'profit_paise': 20,
        }
    )


def test_exact_cash_transfer_return_and_scope_consistency(db):
    accounting_fixture(db)
    service = FinancialIntelligence(db, FinancialFilters(financial_year=2024, as_of=date(2024, 5, 1)))
    metrics = service.expenditure()
    assert metrics['gross_disbursements_paise'] == 15000
    assert metrics['net_disbursements_paise'] == 13000
    assert metrics['refunds_paise'] == 1000
    assert metrics['reversals_paise'] == 500
    assert metrics['eligible_transactions'] == 5
    assert sum(row['_net_paise'] for row in service.evidence('transactions')['items']) == 13000
    assert sum(row['amount_paise'] for row in service.ranking()) == 13000
    assert service.budget()['cash_utilization_ratio'] == 0.65
    assert (
        FinancialIntelligence(db, FinancialFilters(state_id='other')).expenditure()['net_disbursements_paise']
        == 0
    )
    assert (
        FinancialIntelligence(db, FinancialFilters(payment_status='failed')).expenditure()[
            'net_disbursements_paise'
        ]
        == 0
    )
    assert (
        FinancialIntelligence(db, FinancialFilters(sector='health')).expenditure()['net_disbursements_paise']
        == 13000
    )
    assert (
        FinancialIntelligence(db, FinancialFilters(sector='missing')).expenditure()['net_disbursements_paise']
        == 0
    )
    assert (
        FinancialIntelligence(db, FinancialFilters(known_as_of=date(2024, 4, 9))).expenditure()[
            'net_disbursements_paise'
        ]
        == 0
    )
    with pytest.raises(HTTPException):
        FinancialIntelligence(db, FinancialFilters(dataset_id='other'))


def test_accounting_ratios_and_missing_denominators():
    assert ratio(1, 0) is None and ratio(None, 2) is None and ratio(1, -1) is None
    assert invoice_balance(10000, [3000, 2000, -1000])['outstanding_paise'] == 6000
    assert invoice_balance(10000, [12000])['overpaid_paise'] == 2000
    result = concentration([6000, 3000, 1000])
    assert result['hhi_0_10000'] == 4600
    assert result['top_one_share'] == 0.6
    assert concentration([])['top_one_share'] is None
    ratios = financial_ratios(
        {'assets_paise': 300, 'equity_paise': 200, 'profit_paise': 20, 'revenue_paise': 100},
        {'assets_paise': 100, 'equity_paise': 200},
    )
    assert ratios['return_on_average_assets'] == 0.1
    assert ratios['net_profit_margin'] == 0.2
    assert ratios['gross_profit_margin'] is None
    assert ageing_bucket(None, date(2024, 1, 1)) == 'due_date_unavailable'
    assert ageing_bucket('2024-02-01', date(2024, 1, 1)) == 'not_yet_due'
    assert ageing_bucket('2023-12-01', date(2024, 1, 1)) == '31_60_days'
    assert ageing_bucket('2020-01-01', date(2024, 1, 1)) == 'over_365_days'
    assert all(row['calculation_version'] == 'finance-v1' for row in metric_registry())


def test_filters_reject_ambiguous_invalid_and_unknown_inputs():
    for payload in (
        {'month': 1},
        {'quarter': 5},
        {'amount_min': 20, 'amount_max': 10},
        {'date_from': '2024-02-01', 'date_to': '2024-01-01'},
        {'invented_filter': 1},
    ):
        with pytest.raises(ValidationError):
            FinancialFilters(**payload)


def test_feature_snapshot_is_reproducible_and_excludes_future_and_labels(db):
    accounting_fixture(db)
    # First payment has no strictly earlier peer: missing baseline, not artificial zero.
    body = SnapshotRequest(
        entity_type='transactions',
        entity_id='T0',
        observation_date=date(2024, 4, 10),
        known_as_of=date(2024, 4, 10),
    )
    first = feature_snapshot(db, body)
    db.ecosystem_anomaly_ground_truth.insert_one(
        {'dataset_id': 'one', 'transaction_id': 'T0', 'fraud_label': 1}
    )
    db.ecosystem_financial_transactions.insert_one(
        {
            'dataset_id': 'one',
            'id': 'FUTURE',
            'contractor_id': 'C1',
            'effective_from': '2025-01-01',
            'recorded_at': '2025-01-01',
            'amount_paise': 99999999,
        }
    )
    second = feature_snapshot(db, body)
    assert first == second
    assert first['values']['vendor_prior_mean_ratio'] is None
    assert first['values']['payments_30d'] == 0
    with pytest.raises(ValueError):
        model_matrix([first])
    valid = first | {'values': dict.fromkeys(FEATURE_NAMES, 1), 'feature_version': FEATURE_VERSION}
    assert np.isfinite(model_matrix([valid])).all()
    with pytest.raises(ValueError):
        model_matrix([valid, valid | {'dataset_id': 'other'}])


def test_financial_api_authorization_and_unknown_filter_rejection(client, db):
    from .conftest import create_user, login

    accounting_fixture(db)
    create_user(db, 'finance-reader@example.com', 'analyst')
    _, reader = login(client, 'finance-reader@example.com')
    prefix = '/api/v1/intelligence'
    assert client.get(prefix + '/metrics').status_code == 401
    assert client.get(prefix + '/metrics', headers=reader).status_code == 200
    assert client.get(prefix + '/expenditure?unexpected_filter=1', headers=reader).status_code == 422
    result = client.get(prefix + '/expenditure?sector=health', headers=reader)
    assert result.status_code == 200, result.text
    assert result.json()['metrics']['net_disbursements_paise'] == 13000
    assert client.get(prefix + '/features', headers=reader).status_code == 403
    report = client.get(prefix + '/expenditure/export?sector=health', headers=reader)
    assert report.status_code == 200 and '13000' in report.text
    assert 'SYNTHETIC DEMONSTRATION' in report.text


def test_vertical_modules_use_stored_records_and_allocations(client, db):
    from .conftest import create_user, login

    accounting_fixture(db)
    create_user(db, 'financial-admin@example.com', 'admin')
    _, admin = login(client, 'financial-admin@example.com')
    root = '/api/v1/intelligence'
    results = {}
    for module in [
        'budgets',
        'fund-flow',
        'contractors',
        'procurement',
        'project-performance',
        'payments',
        'reconciliation',
        'relationships',
        'risk',
        'data-quality',
    ]:
        response = client.get(root + '/' + module, headers=admin)
        assert response.status_code == 200, (module, response.text)
        results[module] = response.json()
    assert results['fund-flow']['metrics']['net_disbursements_paise'] == 13000
    assert len(results['fund-flow']['edges']) == 5
    failed_flow = client.get(root + '/fund-flow?payment_status=failed', headers=admin).json()
    assert failed_flow['internal_edges'] == []
    assert failed_flow['metrics']['net_disbursements_paise'] == 0
    assert results['procurement']['metrics']['concentration']['top_one_share'] == 1
    assert results['payments']['metrics']['outstanding_paise'] == 6000
    assert results['payments']['items'][0]['ageing_bucket'] == 'due_date_unavailable'
    assert results['reconciliation']['exception_count'] == 0
    assert results['project-performance']['items'][0]['earned_value']['status'] == 'unavailable'
    assert results['risk']['overall_score'] is None
    assert client.get(root + '/options', headers=admin).status_code == 200
    assert client.get(root + '/evidence/budgets', headers=admin).json()['items'][0]['id'] == 'B1'
    assert client.get(root + '/budgets?payment_status=failed', headers=admin).status_code == 422
    assert (
        client.post(
            root + '/features',
            headers=admin,
            json={
                'entity_type': 'transactions',
                'entity_id': 'T0',
                'observation_date': '2024-04-10',
                'known_as_of': '2024-04-10',
            },
        ).status_code
        == 201
    )
    assert len(client.get(root + '/features', headers=admin).json()['items']) == 1


def test_materialized_paths_preserve_historical_cash_and_invoice_balances(db):
    from app.government.accounting import payment_analysis

    accounting_fixture(db)
    raw = FinancialIntelligence(db, FinancialFilters(as_of=date(2024, 5, 1), known_as_of=date(2024, 5, 1)))
    expected = raw.expenditure()
    for row in db.ecosystem_financial_transactions.find({}, {'_id': 0}):
        if row['transaction_type'] == 'internal_transfer' or row['id'] == 'T6':
            continue
        row.update(
            _build_id='build',
            _payment_status='settled',
            _payment_effective_from='2024-04-10',
            _payment_recorded_at='2024-04-10',
            _net_paise=(
                -abs(row['amount_paise'])
                if row['transaction_type'] in ['refund', 'recovery', 'reversal']
                else row['amount_paise']
            ),
        )
        db.intelligence_cash.insert_one(row)
    invoice = db.ecosystem_invoices.find_one({}, {'_id': 0})
    allocations = [
        {
            'dataset_id': 'one',
            'amount_paise': 3000,
            'effective_from': '2024-04-10',
            'recorded_at': '2024-04-10',
            'payment_status': 'settled',
            'payment_effective_from': '2024-04-10',
            'payment_recorded_at': '2024-04-10',
        },
        {
            'dataset_id': 'one',
            'amount_paise': 4000,
            'effective_from': '2024-04-11',
            'recorded_at': '2025-01-01',
            'payment_status': 'settled',
            'payment_effective_from': '2024-04-11',
            'payment_recorded_at': '2025-01-01',
        },
    ]
    db.intelligence_invoices.insert_one(invoice | {'_build_id': 'build', '_allocations': allocations})
    db.intelligence_read_models.insert_one(
        {'dataset_id': 'one', 'status': 'ready', 'build_id': 'build', 'invoice_ready': True}
    )
    cached = FinancialIntelligence(db, raw.filters)
    assert cached.expenditure() == expected
    result = payment_analysis(cached)
    assert result['metrics']['outstanding_paise'] == 6000
    assert result['ageing']['due_date_unavailable']['outstanding_paise'] == 6000
    assert '_allocations' not in result['items'][0]
    assert sum(row['_net_paise'] for row in cached.evidence('transactions')['items']) == 13000
    assert '_build_id' not in cached.evidence('transactions')['items'][0]
    snapshot = feature_snapshot(
        db,
        SnapshotRequest(
            entity_type='transactions',
            entity_id='T0',
            observation_date=date(2024, 4, 11),
            known_as_of=date(2024, 4, 11),
        ),
    )
    assert snapshot['values']['vendor_prior_mean_ratio'] == pytest.approx(4 / 3)
    assert snapshot['values']['payments_7d'] == 2


def test_document_chain_is_scoped_and_synthetic_summaries_are_idempotent(client, db):
    from .conftest import create_user, login

    accounting_fixture(db)
    db.ecosystem_financial_transactions.update_one(
        {'id': 'T0'}, {'$set': {'invoice_id': 'INV1', 'contract_id': 'CON1'}}
    )
    db.ecosystem_invoices.update_one(
        {'id': 'INV1'}, {'$set': {'measurement_id': 'MEAS1', 'contract_id': 'CON1'}}
    )
    db.ecosystem_measurement_entries.insert_one(
        {
            'dataset_id': 'one',
            'id': 'MEAS1',
            'contract_id': 'CON1',
            'project_id': 'P1',
            'effective_from': '2024-04-01',
            'recorded_at': '2024-04-01',
            'certified_paise': 10000,
        }
    )
    create_user(db, 'chain-admin@example.com', 'admin')
    _, admin = login(client, 'chain-admin@example.com')
    create_user(db, 'chain-analyst@example.com', 'analyst')
    _, reader = login(client, 'chain-analyst@example.com')
    path = '/api/v1/intelligence/document-chain/T0'
    chain = client.get(path, headers=admin)
    assert chain.status_code == 200
    assert {node['kind'] for node in chain.json()['nodes']} == {
        'transactions',
        'payments',
        'invoices',
        'measurements',
        'contracts',
        'tenders',
        'projects',
    }
    assert client.post(path + '/prepare', json={}, headers=reader).status_code == 403
    response = client.post(path + '/prepare', json={}, headers=admin)
    assert response.status_code == 201, response.text
    count = db.ecosystem_document_versions.count_documents({})
    assert count == 8
    assert client.post(path + '/prepare', json={}, headers=admin).status_code == 201
    assert db.ecosystem_document_versions.count_documents({}) == count
    assert len(client.get(path, headers=reader).json()['documents']) == count
    assert client.get(path + '?as_of=2023-01-01', headers=admin).status_code == 404
    historical = client.get(path + '?as_of=2024-05-01&known_as_of=2024-05-01', headers=admin)
    assert historical.json()['documents'] == []


def test_existing_model_adapters_accept_only_chronologically_valid_features(db):
    from app.ml.engine import run_model
    from app.schemas.enums import ModelName

    accounting_fixture(db)
    snapshots = []
    for day, identity, amount in [
        ('2024-04-11', 'NEW1', 2000),
        ('2024-04-12', 'NEW2', 4000),
        ('2024-04-13', 'NEW3', 8000),
    ]:
        db.ecosystem_financial_transactions.insert_one(
            {
                'dataset_id': 'one',
                'id': identity,
                'payment_id': identity + '-PAY',
                'contractor_id': 'C1',
                'project_id': 'P1',
                'transaction_type': 'final_expenditure',
                'amount_paise': amount,
                'effective_from': day,
                'recorded_at': day,
            }
        )
        db.ecosystem_payments.insert_one(
            {
                'dataset_id': 'one',
                'id': identity + '-PAY',
                'status': 'settled',
                'effective_from': day,
                'recorded_at': day,
            }
        )
        snapshots.append(
            feature_snapshot(
                db,
                SnapshotRequest(
                    entity_type='transactions',
                    entity_id=identity,
                    observation_date=date.fromisoformat(day),
                    known_as_of=date.fromisoformat(day),
                ),
            )
        )
    matrix = model_matrix(snapshots)
    assert matrix.shape == (3, len(FEATURE_NAMES))
    for model in [
        ModelName.isolation_forest,
        ModelName.extended_isolation_forest,
        ModelName.deep_isolation_forest,
    ]:
        result = run_model(matrix, model, top_k=1, n_estimators=8, random_state=42, n_jobs=1)
        assert len(result.scores) == 3
        assert np.isfinite(result.scores).all()


def test_reconciliation_exceptions_are_persisted_without_ledger_changes(client, db):
    from .conftest import create_user, login

    accounting_fixture(db)
    db.ecosystem_invoices.update_one({'id': 'INV1'}, {'$set': {'net_paise': 8000}})
    db.ecosystem_contractor_financials.update_one({'id': 'FIN1'}, {'$set': {'assets_paise': 400}})
    create_user(db, 'reconciliation-admin@example.com', 'admin')
    _, admin = login(client, 'reconciliation-admin@example.com')
    create_user(db, 'reconciliation-reader@example.com', 'analyst')
    _, reader = login(client, 'reconciliation-reader@example.com')
    root = '/api/v1/intelligence/reconciliation'
    assert client.post(root + '/scan', headers=reader).status_code == 403
    response = client.post(root + '/scan', headers=admin)
    assert response.status_code == 200
    assert response.json()['exception_count'] == 2
    identity = response.json()['items'][0]['id']
    review = {
        'expected_revision': 1,
        'status': 'under_review',
        'note': 'Checking the supporting source records',
    }
    assert client.post(root + '/' + identity + '/review', headers=reader, json=review).status_code == 403
    assert client.post(root + '/' + identity + '/review', headers=admin, json=review).status_code == 200
    assert client.post(root + '/' + identity + '/review', headers=admin, json=review).status_code == 409
    assert db.ecosystem_invoices.find_one({'id': 'INV1'})['net_paise'] == 8000
    assert db.intelligence_exception_reviews.count_documents({}) == 1
    rescanned = client.post(root + '/scan', headers=admin).json()
    preserved = next(item for item in rescanned['items'] if item['id'] == identity)
    assert preserved['revision'] == 2
    assert preserved['status'] == 'under_review'
    narrowed = client.get(root + '?sector=missing', headers=admin).json()
    assert narrowed['checked_records']['financial_statements'] == 0


def test_printable_report_escapes_stored_content_and_keeps_scope(client, db):
    from .conftest import create_user, login

    accounting_fixture(db)
    db.ecosystem_financial_transactions.update_one(
        {'id': 'T0'}, {'$set': {'note': '<script>alert(1)</script>'}}
    )
    create_user(db, 'report-reader@example.com', 'analyst')
    _, reader = login(client, 'report-reader@example.com')
    result = client.get('/api/v1/intelligence/expenditure/report?sector=health', headers=reader)
    assert result.status_code == 200
    assert '<script>' not in result.text
    assert '&lt;script&gt;' in result.text
    assert '13000' in result.text and 'health' in result.text
    assert result.headers['cache-control'] == 'private, no-store'


def test_risk_rules_are_authorized_versioned_and_knowledge_scoped(client, db):
    from .conftest import create_user, login

    accounting_fixture(db)
    create_user(db, 'risk-admin@example.com', 'admin')
    _, admin = login(client, 'risk-admin@example.com')
    create_user(db, 'risk-reader@example.com', 'analyst')
    _, reader = login(client, 'risk-reader@example.com')
    root = '/api/v1/intelligence/risk'
    payload = {
        'version': 'research-test-v2',
        'effective_from': '2024-01-01',
        'expected_revision': 0,
        'unpaid_share': 0.9,
        'top_one_share': 1,
    }
    assert client.post(root + '/rules', headers=reader, json=payload).status_code == 403
    assert client.post(root + '/rules', headers=admin, json=payload).status_code == 201
    assert client.post(root + '/rules', headers=admin, json=payload).status_code == 409
    current = client.get(root, headers=reader).json()
    assert current['rule_version'] == 'research-test-v2'
    assert current['overall_score'] is None
    historical = client.get(root + '?as_of=2024-05-01&known_as_of=2024-05-01', headers=reader).json()
    assert historical['rule_version'] == 'research-rules-v1'
    assert client.post(root + '/assess', headers=reader).status_code == 403
    first = client.post(root + '/assess', headers=admin)
    assert first.status_code == 201, first.text
    second = client.post(root + '/assess', headers=admin)
    assert second.json()['id'] == first.json()['id']
    assert db.intelligence_risk_assessments.count_documents({}) == 1
    assert (
        client.post(
            root + '/rules',
            headers=admin,
            json=payload
            | {
                'expected_revision': 1,
                'version': 'future',
                'effective_from': '9999-01-01',
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            root + '/rules', headers=admin, json=payload | {'weights': {'financial_behavior': 100}}
        ).status_code
        == 422
    )


def test_geographic_time_and_entity_filters_intersect_instead_of_overwriting(db):
    accounting_fixture(db)
    db.ecosystem_geographic_regions.insert_many(
        [
            {'dataset_id': 'one', 'id': 'DIST1', 'state_id': 'STATE1', 'entity_type': 'district'},
            {
                'dataset_id': 'one',
                'id': 'CITY1',
                'state_id': 'STATE1',
                'district_id': 'DIST1',
                'entity_type': 'city',
            },
        ]
    )
    for filters in [
        FinancialFilters(district_id='DIST1', state_id='bad'),
        FinancialFilters(location_id='CITY1', district_id='bad'),
    ]:
        with pytest.raises(HTTPException):
            FinancialIntelligence(db, filters)
    valid = FinancialIntelligence(
        db,
        FinancialFilters(
            financial_year=2024, month=4, quarter=2, date_from=date(2024, 4, 1), date_to=date(2024, 4, 30)
        ),
    )
    assert valid.expenditure()['net_disbursements_paise'] == 13000
    assert (
        FinancialIntelligence(db, FinancialFilters(project_id='P1', sector='missing')).expenditure()[
            'eligible_transactions'
        ]
        == 0
    )
    assert (
        FinancialIntelligence(
            db, FinancialFilters(contract_id='CON1', contract_status='closed')
        ).expenditure()['eligible_transactions']
        == 0
    )
    assert (
        FinancialIntelligence(db, FinancialFilters(contractor_category='missing')).expenditure()[
            'eligible_transactions'
        ]
        == 0
    )
    with pytest.raises(HTTPException):
        FinancialIntelligence(db, FinancialFilters(registration_status='expired'))
    assert (
        FinancialIntelligence(db, FinancialFilters(government_level='state')).expenditure()[
            'eligible_transactions'
        ]
        == 0
    )
    assert FinancialIntelligence(db, FinancialFilters(group_by='sector')).ranking()[0]['_id'] == 'health'
    assert FinancialIntelligence(db, FinancialFilters(group_by='month')).ranking()[0]['_id'] == '2024-04'
    assert (
        FinancialIntelligence(db, FinancialFilters(group_by='financial_year')).ranking()[0]['_id']
        == '2024-25'
    )
    assert FinancialIntelligence(db, FinancialFilters(after='T1', limit=1)).evidence('transactions')[
        'next_cursor'
    ]


def test_earned_value_requires_cost_evidence_and_does_not_use_payments():
    from app.government.accounting import earned_value

    assert earned_value({'payment_paise': 99999, 'physical_progress': 0.5})['status'] == 'unavailable'
    result = earned_value(
        {
            'planned_value_paise': 10000,
            'earned_value_paise': 8000,
            'actual_cost_paise': 9000,
            'cost_baseline_id': 'B1',
            'certified_progress_id': 'M1',
            'actual_cost_reference': 'COST1',
        }
    )
    assert result['cost_variance_paise'] == -1000
    assert result['schedule_variance_paise'] == -2000
    assert result['cost_performance_index'] == pytest.approx(8 / 9)
    assert result['schedule_performance_index'] == 0.8
