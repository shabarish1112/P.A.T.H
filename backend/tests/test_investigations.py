import copy
from datetime import date

import numpy as np
import pytest
from bson import ObjectId
from fastapi import HTTPException
from pydantic import ValidationError

from app.government import investigations as svc
from app.government.financial_detection import detect
from app.ml.hybrid_research import channels, evaluate_channel, validation_selection
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.investigations import CaseCommand, Grant, InvestigationCreate, LifecyclePolicy, Source
from app.services import national_detection

from .conftest import create_user, login


@pytest.fixture()
def investigation(db):
    actors = {}
    for name, roles in {
        'director': ['director'],
        'investigator': ['senior_investigator'],
        'analyst': ['financial_analyst'],
        'reader': ['read_only'],
        'other': ['senior_investigator'],
        'evidence': ['evidence_officer'],
        'department': ['department_reviewer'],
        'research': ['research_analyst', 'government_auditor'],
    }.items():
        identity = ObjectId()
        db.users.insert_one({'_id': identity, 'email': name + '@example.com', 'is_active': True})
        actor = AuthUser(id=str(identity), email=name + '@example.com', role='reviewer', is_active=True)
        actors[name] = actor
        db.investigation_grants.insert_one(
            {'dataset_id': 'one', 'id': actor.id, 'roles': roles, 'departments': ['D'], 'revision': 1}
        )
    db.settings.insert_one({'_id': 'active_dataset_id', 'value': 'one'})
    db.ecosystem_datasets.insert_one({'id': 'one', 'status': 'ready'})
    for kind, identity in [('government_organizations', 'D'), ('contractors', 'C'), ('projects', 'P')]:
        db['ecosystem_' + kind].insert_one(
            {'dataset_id': 'one', 'id': identity, 'effective_from': '2020-01-01', 'recorded_at': '2020-01-01'}
        )
    transaction = {
        'id': 'T',
        'dataset_id': 'one',
        'contractor_id': 'C',
        'project_id': 'P',
        'agency_id': 'A',
        'department_id': 'D',
        'invoice_id': 'I',
        'payment_id': 'PAY',
        'amount_paise': 1000,
        'transaction_type': 'final_expenditure',
        'effective_from': '2020-01-01',
        'recorded_at': '2020-01-01',
    }
    db.ecosystem_financial_transactions.insert_one(dict(transaction))
    db.ecosystem_payments.insert_one(
        {
            'dataset_id': 'one',
            'id': 'PAY',
            'status': 'settled',
            'effective_from': '2020-01-01',
            'recorded_at': '2020-01-01',
        }
    )
    row = svc.create(
        db,
        'one',
        actors['investigator'],
        InvestigationCreate(
            title='Review payment evidence',
            description='Check this source payment against supporting records.',
            category='financial_discrepancy',
            reporting_authority='Simulated audit office',
            department_id='D',
            sources=[Source(kind='transactions', id='T')],
        ),
    )
    return actors, row, transaction


def apply(db, actor, row, action, **fields):
    return svc.command(
        db,
        'one',
        actor,
        row['id'],
        CaseCommand(
            expected_revision=row['revision'],
            action=action,
            reason='Documented synthetic investigation evidence.',
            **fields,
        ),
    )


def test_full_independent_supervision_and_recovery(db, investigation):
    actors, row, _ = investigation
    director, investigator = actors['director'], actors['investigator']
    row = apply(db, director, row, 'assign', user_id=investigator.id, supervisor_id=director.id)
    for status in [
        'preliminary_review',
        'case_opened',
        'investigator_assigned',
        'evidence_collection',
        'financial_analysis',
    ]:
        row = apply(db, investigator, row, 'transition', status=status)
    row = apply(
        db,
        investigator,
        row,
        'task',
        title='Check invoice',
        user_id=investigator.id,
        due_date=date(2020, 1, 1),
    )
    row = apply(db, investigator, row, 'task_status', item_id=row['tasks'][0]['id'], status='completed')
    row = apply(db, investigator, row, 'response_request', due_date=date(2026, 12, 1))
    row = apply(db, investigator, row, 'transition', status='response_requested')
    row = apply(db, actors['department'], row, 'response', item_id=row['responses'][0]['id'])
    row = apply(
        db, investigator, row, 'response_review', item_id=row['responses'][0]['id'], status='sufficient'
    )
    row = apply(db, investigator, row, 'transition', status='response_received')
    evidence = row['evidence'][0]['id']
    row = apply(
        db,
        investigator,
        row,
        'exposure',
        exposure_kind='estimated',
        financial_key='transactions:T',
        amount_paise=1000,
        evidence_ids=[evidence],
    )
    row = apply(
        db,
        investigator,
        row,
        'finding',
        status='accounting_inconsistency',
        policy='Fixture accounting policy',
        limitations='Isolated simulated test fixture only.',
        evidence_ids=[evidence],
        financial_key='transactions:T',
        amount_paise=1000,
    )
    finding = row['findings'][0]['id']
    for status in ['findings_drafted', 'supervisory_review']:
        row = apply(db, investigator, row, 'transition', status=status)
    with pytest.raises(HTTPException):
        apply(db, investigator, row, 'finding_review', item_id=finding, status='approved')
    row = apply(db, director, row, 'finding_review', item_id=finding, status='approved')
    row = apply(db, director, row, 'transition', status='decision_recorded')
    row = apply(db, director, row, 'recovery', item_id=finding, amount_paise=1000, due_date=date(2026, 12, 1))
    obligation = row['recoveries'][0]['id']
    row = apply(
        db, director, row, 'recovery_adjustment', item_id=obligation, finding_id=finding, amount_paise=900
    )
    row = apply(
        db, director, row, 'recovery_adjustment', item_id=obligation, finding_id=finding, amount_paise=1000
    )
    assert len(row['recoveries'][0]['adjustments']) == 2
    with pytest.raises(HTTPException):
        apply(db, director, row, 'transition', status='closed')
    db.ecosystem_financial_transactions.insert_one(
        {
            'id': 'REC',
            'dataset_id': 'one',
            'contractor_id': 'C',
            'agency_id': 'A',
            'payment_id': 'REC-PAY',
            'transaction_type': 'recovery',
            'amount_paise': 1000,
        }
    )
    db.ecosystem_payments.insert_one(
        {'id': 'REC-PAY', 'dataset_id': 'one', 'status': 'settled', 'amount_paise': 1000}
    )
    row = apply(
        db,
        director,
        row,
        'settlement',
        item_id=row['recoveries'][0]['id'],
        source=Source(kind='transactions', id='REC'),
    )
    metrics = svc.financials([row])
    assert metrics['outstanding_recovery_paise'] == 0 and metrics['recovered_paise'] == 1000
    assert metrics['verified_discrepancy_paise'] == 1000 and metrics['established_loss_paise'] is None
    with pytest.raises(HTTPException):
        apply(
            db, director, row, 'recovery_adjustment', item_id=obligation, finding_id=finding, amount_paise=999
        )
    row = apply(db, director, row, 'transition', status='closed')
    with pytest.raises(HTTPException):
        apply(db, investigator, row, 'note')
    row = apply(db, investigator, row, 'transition', status='reopened')
    assert row['closure_date'] is None
    stored = list(db.investigation_versions.find({'id': row['id']}).sort('revision', 1))
    assert all(
        b['previous_checksum'] == a['record_checksum'] for a, b in zip(stored[:-1], stored[1:], strict=True)
    )
    assert len(stored) == row['revision']


def test_scope_confidentiality_integrity_and_correlation(db, investigation):
    actors, row, _ = investigation
    with pytest.raises(HTTPException) as denied:
        svc.permit(db, 'one', actors['other'], row)
    assert denied.value.status_code == 403
    reader = actors['reader']
    with pytest.raises(HTTPException):
        apply(db, reader, row, 'note')
    row = apply(db, actors['investigator'], row, 'note', classification='restricted')
    serialized = svc.serialize(row, svc.grant(db, 'one', reader.id))
    assert not serialized['notes'] and 'reason' not in serialized['event']
    with pytest.raises(HTTPException):
        svc.current(db, 'two', row['id'])
    assert svc.visible(db, 'one', reader)
    duplicate = InvestigationCreate(
        title='Another financial review',
        description='Same source must be correlated before creating another case.',
        category='financial_discrepancy',
        department_id='D',
        reporting_authority='Test audit',
        sources=[Source(kind='transactions', id='T')],
    )
    with pytest.raises(HTTPException) as conflict:
        svc.create(db, 'one', actors['investigator'], duplicate)
    assert conflict.value.status_code == 409
    linked = svc.create(
        db,
        'one',
        actors['investigator'],
        duplicate.model_copy(
            update={
                'related_case_id': row['id'],
                'correlation_reason': 'Separate scope documented and linked explicitly.',
            }
        ),
    )
    assert linked['links'][0]['case_id'] == row['id']
    ev = row['evidence'][0]
    for state in ['verified', 'accessed', 'transferred', 'exported', 'archived']:
        row = apply(db, actors['evidence'], row, 'evidence_event', item_id=ev['id'], status=state)
    assert len(row['evidence'][0]['events']) == 6
    row = apply(
        db,
        actors['investigator'],
        row,
        'entity',
        source=Source(kind='projects', id='P'),
        evidence_ids=[ev['id']],
    )
    row = apply(
        db, actors['investigator'], row, 'graph_view', as_of=date(2020, 1, 1), hidden_nodes=['contractors:C']
    )
    row = apply(db, actors['investigator'], row, 'link_case', item_id=linked['id'])
    assert row['graph_views'] and row['links']
    with pytest.raises(HTTPException):
        svc.command(
            db,
            'one',
            actors['investigator'],
            row['id'],
            CaseCommand(expected_revision=1, action='note', reason='Stale state is not accepted.'),
        )
    db.investigation_versions.update_one(
        {'id': row['id'], 'revision': row['revision']}, {'$set': {'title': 'Tampered'}}
    )
    with pytest.raises(HTTPException) as corrupted:
        svc.current(db, 'one', row['id'])
    assert corrupted.value.status_code == 409


@pytest.mark.parametrize(
    'action,fields',
    [
        ('assign', {}),
        ('assign', {'user_id': 'bad', 'supervisor_id': 'bad'}),
        ('transition', {'status': 'closed'}),
        ('evidence', {}),
        ('entity', {'source': Source(kind='projects', id='P')}),
        ('task', {}),
        ('task_status', {'item_id': 'missing'}),
        ('response_request', {}),
        ('response', {'item_id': 'missing'}),
        ('response_review', {'item_id': 'missing'}),
        ('finding', {'status': 'fraud'}),
        ('finding', {'status': 'no_adverse'}),
        ('finding_review', {'item_id': 'missing'}),
        ('exposure', {}),
        ('recovery', {'item_id': 'missing'}),
        ('settlement', {'item_id': 'missing'}),
        ('link_case', {'item_id': 'missing'}),
        ('evidence_event', {'item_id': 'missing'}),
    ],
)
def test_invalid_case_commands_fail_closed(db, investigation, action, fields):
    actors, row, _ = investigation
    with pytest.raises(HTTPException):
        apply(db, actors['director'], row, action, **fields)
    assert svc.current(db, 'one', row['id'])['revision'] == 1


def test_grant_boundaries_and_typed_values(db, investigation):
    actors, row, _ = investigation
    administrator = actors['director'].model_copy(update={'role': Role.admin})
    with pytest.raises(HTTPException):
        svc.set_grant(db, 'one', actors['director'], Grant(user_id=actors['reader'].id, roles=['read_only']))
    result = svc.set_grant(
        db,
        'one',
        administrator,
        Grant(
            user_id=actors['reader'].id, roles=['government_auditor'], departments=['D'], expected_revision=1
        ),
    )
    assert result['revision'] == 2
    with pytest.raises(HTTPException):
        svc.set_grant(db, 'one', administrator, Grant(user_id=actors['reader'].id, roles=[]))
    assert svc.grant(db, 'two', actors['reader'].id)['roles'] == []
    with pytest.raises(ValidationError):
        CaseCommand(action='exposure', expected_revision=1, reason='Strict financial type.', amount_paise=1.5)
    with pytest.raises(HTTPException):
        svc.source(db, 'one', Source(kind='unknown', id='T'))
    with pytest.raises(HTTPException):
        svc.current(db, 'one', row['id'], '2000-01-01')


def test_accounting_rules_do_not_flag_valid_instalments():
    record = {
        'id': 'T',
        'amount_paise': 100,
        'transaction_type': 'final_expenditure',
        'effective_from': '2020-01-01',
    }
    invoice = {'id': 'I', 'gross_paise': 300, 'deductions_paise': 30, 'net_paise': 270}
    context = {
        'invoice': invoice,
        'payment': {'amount_paise': 100},
        'allocations': [{'id': 'A', 'amount_paise': 100}],
        'invoice_paid_before': 100,
    }
    assert detect(record, context) == []
    broken = copy.deepcopy(context)
    broken['invoice'].update(net_paise=50)
    broken.update(
        allocations=[{'id': 'A', 'amount_paise': 90}],
        measurement={'id': 'M', 'certified_paise': 200},
        contract={'id': 'C', 'approved_paise': 20},
        duplicate_payment_id='T0',
    )
    found = detect(record, broken)
    assert {r['detector_id'] for r in found} == {
        'invoice_arithmetic',
        'excess_invoice_payable',
        'payment_allocation',
        'duplicate_settled_payment_reference',
        'invoice_exceeds_certified',
        'contract_value_exceeded',
    }
    assert all(r['normalized_score'] is None and r['evidence'] for r in found)
    assert {r['detector_id'] for r in detect(record | {'transaction_type': 'reversal'}, {})} == {
        'missing_financial_source',
        'invalid_reversal_relationship',
    }


def test_hybrid_validation_selection_and_uncertainty():
    rows = [
        {
            'entity_id': str(i),
            'group_id': str(i),
            'values': {
                'burst_vs_prior30': 4 if i else 0,
                'payments_3d': 3 if i else 0,
                'vendor_mean_ratio': 2,
                'vendor_median_ratio': 2,
                'invoice_net_error': 0,
                'allocation_error': 0,
                'invoice_ratio': 0.5,
                'unlinked_reversal': 0,
                'prior_reference_seen': 0,
                'outside_approved_hours': 0,
                'certified_ratio': 0.5,
            },
        }
        for i in range(4)
    ]
    truth = [
        {
            'entity_id': str(i),
            'group_id': str(i),
            'label': int(i > 0),
            'category': 'frequency' if i else 'normal',
        }
        for i in range(4)
    ]
    values = channels(rows)
    selected = validation_selection(rows, truth, values)
    result = evaluate_channel(rows, truth, values['temporal'], selected['thresholds']['temporal'])
    assert result['metrics']['recall'] == 1
    assert not result['promotion_gate'][
        'passed'
    ]  # Too few independent positives; never promote this fixture.
    assert np.isfinite(values['contextual']).all()


def test_investigation_api_exports_and_lazy_scope(client, db, investigation):
    actors, row, _ = investigation
    create_user(db, 'cases-admin@example.com', 'admin')
    token, headers = login(client, 'cases-admin@example.com')
    assert token
    root = '/api/v1/investigations'
    response = client.get(root + '/access', headers=headers)
    assert response.status_code == 200 and response.json()['users']
    assert client.get(root, headers=headers).json()['summary']['open_cases'] == 1
    assert client.get(root + '?q=missing', headers=headers).json()['items'] == []
    assert client.get(root + '/' + row['id'], headers=headers).json()['revision'] == 1
    for part in ['evidence', 'entities', 'tasks', 'timeline', 'findings']:
        assert client.get(root + '/' + row['id'] + '/parts/' + part, headers=headers).status_code == 200
    report = client.get(root + '/' + row['id'] + '/reports/html', headers=headers)
    assert 'NOT AN OFFICIAL GOVERNMENT INVESTIGATION' in report.text
    assert report.headers['cache-control'] == 'private, no-store'
    assert client.get(root + '/' + row['id'] + '/reports/csv', headers=headers).status_code == 200
    assert client.get(root + '/' + row['id'] + '/parts/unknown', headers=headers).status_code == 422
    assert client.get(root + '/hybrid-report', headers=headers).json()['report'] is None
    assert client.get(root + '/national-jobs', headers=headers).status_code == 200
    assert client.get(root + '/observations', headers=headers).status_code == 200
    assert (
        client.get(
            root + '/' + row['id'] + '/graph?contractor=wrong&as_of=2020-01-01', headers=headers
        ).status_code
        == 422
    )
    assert (
        client.get(
            root + '/' + row['id'] + '/graph?contractor=C&as_of=2020-01-01', headers=headers
        ).status_code
        == 200
    )


def test_national_pass_start_guard_and_failure(db, investigation, monkeypatch, tmp_path):
    monkeypatch.setattr(national_detection, 'ROOT', tmp_path)
    job = national_detection.start(db, 'one', date(2026, 11, 26))
    with pytest.raises(HTTPException):
        national_detection.start(db, 'one', date(2026, 11, 26))
    national_detection.execute(db, 'missing')

    # Driver/server aggregation failure must persist a failed resumable job, not a false completion.
    class FailingFinance:
        def __init__(self, *args):
            raise RuntimeError('Injected infrastructure failure')

    monkeypatch.setattr(national_detection, 'FinancialIntelligence', FailingFinance)
    with pytest.raises(RuntimeError):
        national_detection.execute(db, job['id'])
    assert db.financial_detection_jobs.find_one({'id': job['id']})['status'] == 'failed'
    resumed = national_detection.start(db, 'one', date(2026, 11, 26))
    assert resumed['id'] == job['id']


def test_lifecycle_policy_cannot_bypass_supervision(db, investigation):
    actors, row, _ = investigation
    admin = actors['director'].model_copy(update={'role': Role.admin})
    transitions = {key: sorted(value) for key, value in svc.TRANSITIONS.items()}
    illegal = copy.deepcopy(transitions)
    illegal['observation_received'] = ['decision_recorded']
    with pytest.raises(HTTPException) as bypass:
        svc.set_policy(
            db,
            'one',
            admin,
            LifecyclePolicy(
                expected_revision=0, transitions=illegal, reason='Forbidden shortcut to a final decision.'
            ),
        )
    assert bypass.value.status_code == 422
    with pytest.raises(HTTPException):
        svc.set_policy(
            db,
            'one',
            actors['director'],
            LifecyclePolicy(
                expected_revision=0,
                transitions=transitions,
                reason='Only technical administrators configure policy.',
            ),
        )
    transitions['observation_received'] = []
    policy = svc.set_policy(
        db,
        'one',
        admin,
        LifecyclePolicy(
            expected_revision=0, transitions=transitions, reason='Temporarily pause preliminary intake.'
        ),
    )
    assert policy['revision'] == 1
    with pytest.raises(HTTPException):
        apply(db, actors['director'], row, 'transition', status='preliminary_review')
    with pytest.raises(HTTPException):
        svc.set_policy(
            db,
            'one',
            admin,
            LifecyclePolicy(
                expected_revision=0, transitions=transitions, reason='Stale configuration must be rejected.'
            ),
        )


def test_expired_lease_cannot_commit_a_case_revision(db, investigation, monkeypatch):
    actors, row, _ = investigation
    monkeypatch.setattr(svc.LeaseRepository, 'renew', lambda *args: False)
    with pytest.raises(HTTPException) as expired:
        apply(db, actors['investigator'], row, 'note')
    assert expired.value.status_code == 409
    assert svc.current(db, 'one', row['id'])['revision'] == 1
    assert db.locks.count_documents({}) == 0


def test_overlapping_sources_are_correlated_without_exposing_restricted_case_ids(db, investigation):
    actors, row, transaction = investigation
    keys = svc.financial_source_keys({'kind': 'transactions', 'id': 'T'}, transaction)
    assert ('invoices', 'I') in keys
    assert svc.related(db, 'one', actors['other'], [Source(kind='transactions', id='T')]) == [
        'restricted-related-case'
    ]
    assert svc.related(db, 'one', actors['director'], [Source(kind='transactions', id='T')]) == [row['id']]


def test_report_html_escapes_text_and_distinguishes_missing_money():
    from app.routes.investigations import render_report_value

    rendered = render_report_value(
        {'note': '<script>unsafe</script>', 'impact_paise': 12345, 'unknown_paise': None, 'events': []}
    )
    assert '<script>' not in rendered and '&lt;script&gt;' in rendered
    assert '₹123.45' in rendered and 'Unavailable / not recorded' in rendered


def test_research_observations_cannot_be_reclassified_as_financial_rules(db, investigation):
    actors, _, _ = investigation
    db.financial_observations.insert_one(
        {'id': 'O', 'dataset_id': 'one', 'department_id': 'D', 'entity_id': 'T', 'channel': 'temporal'}
    )
    body = InvestigationCreate(
        title='Review contextual observation',
        category='unusual_expenditure',
        department_id='D',
        description='This unpromoted observation must remain explicitly restricted.',
        reporting_authority='Synthetic audit',
        initiation_source='financial_rule',
        sources=[Source(kind='rule_observations', id='O')],
    )
    with pytest.raises(HTTPException) as denied:
        svc.create(db, 'one', actors['director'], body)
    assert denied.value.status_code == 422


def test_evidence_access_export_journal_is_checksummed_and_scoped(db, investigation):
    actors, row, _ = investigation
    svc.record_custody(db, row, actors['reader'], 'accessed')
    svc.record_custody(db, row, actors['director'], 'exported')
    records = list(db.investigation_custody.find({}, {'_id': 0}).sort('sequence', 1))
    assert len(records) == 2 and records[1]['previous_checksum'] == records[0]['checksum']
    assert all(
        record['checksum'] == svc.checksum({k: v for k, v in record.items() if k != 'checksum'})
        for record in records
    )
    broken = copy.deepcopy(row)
    broken['evidence'][0]['snapshot']['amount_paise'] = 5
    with pytest.raises(HTTPException):
        svc.record_custody(db, broken, actors['director'], 'accessed')


def test_cross_department_evidence_and_superseded_findings_are_not_silently_exposed(db, investigation):
    actors, row, _ = investigation
    db.ecosystem_invoices.insert_one({'dataset_id': 'one', 'id': 'OUT', 'department_id': 'OTHER'})
    with pytest.raises(HTTPException) as denied:
        apply(db, actors['investigator'], row, 'evidence', source=Source(kind='invoices', id='OUT'))
    assert denied.value.status_code == 403
    row['findings'] = [
        {
            'id': 'old',
            'previous_version': None,
            'review': {'status': 'approved'},
            'outcome': 'accounting_inconsistency',
            'financial_impact_paise': 1000,
            'financial_key': 'transactions:T',
            'supporting_evidence': [row['evidence'][0]['id']],
        },
        {
            'id': 'new',
            'previous_version': 'old',
            'review': {'status': 'approved'},
            'outcome': 'accounting_inconsistency',
            'financial_impact_paise': 500,
            'financial_key': 'transactions:T',
            'supporting_evidence': [row['evidence'][0]['id']],
        },
    ]
    assert svc.financials([row])['verified_discrepancy_paise'] == 500
    row['exposures'] = [
        {'kind': 'estimated', 'financial_key': 'transactions:T', 'amount_paise': value}
        for value in (1000, 500)
    ]
    assert svc.financials([row])['estimated_exposure_paise'] == 500


def test_case_sections_exceed_200_without_growing_revision_document(db, investigation):
    actors, row, _ = investigation
    previous_checksum = row['record_checksum']
    row = copy.deepcopy(row)
    row['revision'] += 1
    row.pop('initial_correlation', None)
    row['previous_checksum'] = previous_checksum
    row['notes'] = [
        {'id': f'N{i}', 'classification': 'internal', 'reason': f'Observation {i}'} for i in range(200)
    ]
    svc.insert(db, 'investigation_versions', row, actors['director'], 'investigation.test_seed')
    row = apply(db, actors['director'], row, 'note')
    stored = svc.current(db, 'one', row['id'], load_parts=False)
    assert stored['notes'] == [] and len(stored['_parts']['notes']) == 9
    assert len(svc.current(db, 'one', row['id'])['notes']) == 201
    assert db.investigation_versions.count_documents({'id': row['id']}) == 3
    page = svc.part_page(db, stored, 'notes', {'roles': ['director']}, 195, 5)
    assert [item['id'] for item in page['items']] == [f'N{i}' for i in range(195, 200)]
    assert page['next_offset'] == 200
    last = svc.part_page(db, stored, 'notes', {'roles': ['director']}, 200, 5)
    assert len(last['items']) == 1 and last['next_offset'] is None
    assert stored['previous_checksum'] != previous_checksum


def test_paginated_sections_filter_confidential_items_and_detect_tampering(db, investigation):
    actors, row, _ = investigation
    row = copy.deepcopy(row)
    row['revision'] += 1
    row.pop('initial_correlation', None)
    row['notes'] = [
        {'id': str(i), 'classification': 'restricted' if i % 2 else 'internal'} for i in range(60)
    ]
    svc.insert(db, 'investigation_versions', row, actors['director'], 'investigation.test_seed')
    stored = svc.current(db, 'one', row['id'], load_parts=False)
    page = svc.part_page(db, stored, 'notes', {'roles': ['read_only']}, 20, 5)
    assert [item['id'] for item in page['items']] == ['40', '42', '44', '46', '48']
    assert page['next_offset'] == 25
    digest = stored['_parts']['notes'][0]
    db.investigation_parts.update_one({'digest': digest}, {'$set': {'items': []}})
    with pytest.raises(HTTPException, match='integrity'):
        svc.part_page(db, stored, 'notes', {'roles': ['director']}, 0, 5)


def test_legacy_inline_case_revision_remains_readable(db, investigation):
    actors, row, _ = investigation
    legacy = copy.deepcopy(row)
    legacy.pop('_parts', None)
    legacy.pop('initial_correlation', None)
    legacy['id'] = 'LEGACY-CASE'
    legacy['record_checksum'] = svc.checksum({k: v for k, v in legacy.items() if k != 'record_checksum'})
    db.investigation_versions.insert_one(legacy)
    retrieved = svc.current(db, 'one', 'LEGACY-CASE')
    assert retrieved['evidence'] == row['evidence']
    assert (
        svc.part_page(db, retrieved, 'evidence', {'roles': ['director']}, 0, 25)['items'] == row['evidence']
    )


def test_inline_compatibility_mode_preserves_existing_case_and_byte_limits(db, investigation, monkeypatch):
    from app.core.config import get_settings

    actors, row, _ = investigation
    monkeypatch.setenv('INVESTIGATION_STORAGE_MODE', 'inline')
    get_settings.cache_clear()
    row = apply(db, actors['director'], row, 'note')
    saved = db.investigation_versions.find_one({'id': row['id'], 'revision': row['revision']})
    assert '_parts' not in saved and len(saved['notes']) == 1
    assert len(svc.current(db, 'one', row['id'])['evidence']) == 1
