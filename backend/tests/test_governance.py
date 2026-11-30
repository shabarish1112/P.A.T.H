from datetime import date

import pytest
from fastapi import HTTPException

from app.government import workflows as service
from app.government.lifecycle import latest_record, record_series
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.governance import CaseCreate, CaseTransition, DocumentCreate, DocumentTransition


def actor(role=Role.admin, identity='reviewer-one'):
    return AuthUser(id=identity, email='test@example.com', role=role, is_active=True)


def sources(db):
    db.ecosystem_contractors.insert_one({'dataset_id': 'one', 'id': 'SYN-CON-0'})
    service.initialize_workflows(db)


def test_case_workflow_conflicts_roles_and_history(db):
    sources(db)
    admin = actor()
    row = service.create_case(
        db,
        'one',
        admin,
        CaseCreate(
            contractor_id='SYN-CON-0',
            category='audit_observation',
            title='Check records',
            description='A simulated observation',
            exposure_paise=100,
        ),
    )
    with pytest.raises(HTTPException) as denied:
        service.transition_case(
            db,
            'one',
            actor(Role.reviewer, 'other'),
            row['id'],
            CaseTransition(expected_revision=1, to_status='assigned', note='Assign review'),
        )
    assert denied.value.status_code == 403
    statuses = [
        'assigned',
        'under_review',
        'response_requested',
        'response_received',
        'findings_recorded',
        'corrective_action',
        'resolved',
        'closed',
        'reopened',
    ]
    for status in statuses:
        row = service.transition_case(
            db,
            'one',
            admin,
            row['id'],
            CaseTransition(
                expected_revision=row['revision'],
                to_status=status,
                note='Recorded review action',
                response='Documents supplied',
                finding_type='exonerated',
                recovery_paise=0,
            ),
        )
    assert row['revision'] == 10
    assert db.ecosystem_case_versions.count_documents({'id': row['id']}) == 10
    assert db.ecosystem_case_versions.find_one({'id': row['id'], 'revision': 1})['status'] == 'open'
    with pytest.raises(HTTPException) as conflict:
        service.transition_case(
            db,
            'one',
            admin,
            row['id'],
            CaseTransition(
                expected_revision=1,
                to_status='assigned',
                note='Stale action',
            ),
        )
    assert conflict.value.status_code == 409
    with pytest.raises(HTTPException):
        service.current(db, 'another', 'cases', row['id'])
    with pytest.raises(HTTPException):
        service.create_case(
            db,
            'one',
            actor(Role.analyst),
            CaseCreate(
                contractor_id='SYN-CON-0',
                category='audit_observation',
                title='Blocked',
                description='Denied action',
            ),
        )


def test_document_revisions_access_and_corruption(db):
    sources(db)
    admin = actor()
    row = service.create_document(
        db,
        'one',
        admin,
        DocumentCreate(
            entity_type='contractors',
            entity_id='SYN-CON-0',
            category='registration',
            title='Synthetic registration',
            body='Initial evidence',
            issue_date=date(2020, 1, 1),
            access_classification='restricted',
        ),
    )
    assert service.WATERMARK in service.checked_content(row)
    with pytest.raises(HTTPException) as denied:
        service.ensure_access(actor(Role.analyst), row)
    assert denied.value.status_code == 403
    for status in [
        'submitted',
        'rejected',
        'draft',
        'submitted',
        'pending_verification',
        'verified',
        'archived',
    ]:
        row = service.transition_document(
            db,
            'one',
            admin,
            row['id'],
            DocumentTransition(
                expected_revision=row['revision'],
                to_status=status,
                note='Review synthetic evidence',
                corrected_body='Corrected evidence' if status == 'draft' else None,
            ),
        )
    assert 'Corrected evidence' in service.checked_content(row)
    first = db.ecosystem_document_versions.find_one({'id': row['id'], 'revision': 1})
    assert 'Initial evidence' in first['body']
    with pytest.raises(HTTPException):
        service.checked_content(row | {'body': 'tampered'})
    with pytest.raises(HTTPException):
        service.current(db, 'one', 'documents', row['id'], known_as_of=date(2019, 1, 1))
    assert db.audit_logs.count_documents({}) >= 8


def test_lifecycle_visibility_and_half_open_intervals(db):
    records = list(
        record_series(
            'one',
            'ownership',
            'SYN-CON-0',
            [
                ('2011-04-01', {'owners': ['first']}, 'appointment'),
                ('2018-04-01', {'owners': ['second']}, 'transfer'),
            ],
        )
    )
    db.ecosystem_lifecycle_records.insert_many(records)
    assert latest_record(db, 'one', 'ownership', 'SYN-CON-0') is None
    db.ecosystem_enrichment_jobs.insert_one(
        {'dataset_id': 'one', 'name': 'level2-closure-v1', 'status': 'ready'}
    )
    previous = latest_record(db, 'one', 'ownership', 'SYN-CON-0', date(2018, 3, 31))
    current = latest_record(db, 'one', 'ownership', 'SYN-CON-0', date(2018, 4, 1))
    assert previous['payload']['owners'] == ['first']
    assert current['payload']['owners'] == ['second']
    assert db.ecosystem_lifecycle_records.find_one({'id': current['source_event_id']})
    assert latest_record(db, 'other', 'ownership', 'SYN-CON-0') is None
    known = latest_record(db, 'one', 'ownership', 'SYN-CON-0', date(2019, 1, 1), date(2017, 1, 1))
    assert known['payload']['owners'] == ['first']


def test_additive_enrichment_is_validated_and_idempotent(db):
    from app.government.lifecycle import enrich

    db.ecosystem_datasets.insert_one({'id': 'one', 'status': 'ready', 'manifest': {'synthetic': True}})
    for index in range(10):
        identity = f'SYN-CON-{index}'
        db.ecosystem_contractors.insert_one(
            {
                'dataset_id': 'one',
                'id': identity,
                'name': f'Synthetic Contractor {index}',
                'establishment_date': '2001-01-01',
                'capacity_paise': 100000,
                'registered_state_id': 'PATH-GEO-01',
                'operating_state_ids': ['PATH-GEO-01'],
            }
        )
        db.ecosystem_contracts.insert_one(
            {
                'dataset_id': 'one',
                'id': f'CONTRACT-{index}',
                'agency_id': 'AGENCY-0',
                'project_id': f'PROJECT-{index}',
                'contractor_id': identity,
                'effective_from': '2020-01-01',
                'approved_paise': 10000,
            }
        )
    db.ecosystem_contractor_financials.insert_one(
        {
            'dataset_id': 'one',
            'id': 'FIN-0',
            'contractor_id': 'SYN-CON-0',
            'effective_from': '2012-03-31',
            'financial_year': '2011-12',
            'assets_paise': 100,
            'equity_paise': 75,
        }
    )
    result = enrich(db, 'one')
    assert result['status'] == 'ready'
    assert result['validation']['document_checksums_checked'] == 81
    assert enrich(db, 'one')['counts'] == result['counts']
    assert db.ecosystem_contracts.count_documents({}) == 10
    old = latest_record(db, 'one', 'ownership', 'SYN-CON-1', date(2017, 1, 1))
    new = latest_record(db, 'one', 'ownership', 'SYN-CON-1', date(2019, 1, 1))
    assert len(old['payload']['owners']) == 1
    assert len(new['payload']['owners']) == 2
    closed = latest_record(db, 'one', 'identity', 'SYN-CON-9', date(2026, 11, 26))
    assert closed['payload']['operational_status'] == 'closed'


def test_governance_http_permissions_scope_and_document_preview(client, db):
    from .conftest import create_user, login

    sources(db)
    db.settings.insert_one({'_id': 'active_dataset_id', 'value': 'one'})
    db.ecosystem_datasets.insert_one({'id': 'one', 'status': 'ready'})
    create_user(db, 'governance-admin@example.com', 'admin')
    _, admin = login(client, 'governance-admin@example.com')
    create_user(db, 'governance-reader@example.com', 'analyst')
    _, reader = login(client, 'governance-reader@example.com')
    path = '/api/v1/governance'
    payload = {
        'entity_type': 'contractors',
        'entity_id': 'SYN-CON-0',
        'category': 'registration',
        'title': 'Synthetic certificate',
        'body': 'Synthetic evidence',
        'issue_date': '2020-01-01',
        'access_classification': 'restricted',
    }
    assert client.post(path + '/documents', json=payload, headers=reader).status_code == 403
    response = client.post(path + '/documents', json=payload, headers=admin)
    assert response.status_code == 201, response.text
    identity = response.json()['id']
    endpoint = path + '/documents/' + identity
    assert client.get(endpoint, headers=reader).status_code == 403
    assert client.get(endpoint + '/content', headers=reader).status_code == 403
    assert client.get(endpoint + '/history', headers=reader).status_code == 403
    assert client.get(endpoint + '/preview', headers=admin).json()['content'].startswith(service.WATERMARK)
    assert (
        'attachment'
        in client.get(endpoint + '/content?download=true', headers=admin).headers['content-disposition']
    )
    assert client.get(endpoint + '?revision=1', headers=admin).json()['revision'] == 1
    assert len(client.get(endpoint + '/history', headers=admin).json()['items']) == 1
    assert client.get(path + '/documents', headers=reader).json()['items'] == []
    assert len(client.get(path + '/documents?q=certificate&status=draft', headers=admin).json()['items']) == 1
    summary = client.get(path + '/cases/dashboard/summary', headers=admin)
    assert summary.status_code == 200
    assert summary.json()['case_statuses'] == {}
    result = client.get(path + '/contractors/SYN-CON-0/lifecycle?compare_to=2018-01-01', headers=admin)
    assert result.status_code == 200
    assert not result.json()['current']['eligible_under_simulated_policy']
    case = client.post(
        path + '/cases',
        headers=admin,
        json={
            'contractor_id': 'SYN-CON-0',
            'title': 'HTTP case test',
            'description': 'Synthetic review observation',
        },
    )
    assert case.status_code == 201
    case_id = case.json()['id']
    moved = client.post(
        path + '/cases/' + case_id + '/transitions',
        headers=admin,
        json={
            'expected_revision': 1,
            'to_status': 'assigned',
            'note': 'Reviewer assigned',
        },
    )
    assert moved.status_code == 200
    assert client.get(path + '/cases/' + case_id, headers=admin).json()['revision'] == 2
    case_list = client.get(path + '/cases?limit=1&status=assigned&contractor_id=SYN-CON-0', headers=admin)
    assert case_list.json()['items'][0]['id'] == case_id
    assert (
        len(client.get(path + '/cases/' + case_id + '/history?limit=1', headers=admin).json()['items']) == 1
    )
    moved_doc = client.post(
        endpoint + '/transitions',
        headers=admin,
        json={
            'expected_revision': 1,
            'to_status': 'submitted',
            'note': 'Evidence submitted',
        },
    )
    assert moved_doc.status_code == 200
    assert client.get(endpoint + '?revision=999', headers=admin).status_code == 404
    assert client.get(endpoint + '/content?revision=999', headers=admin).status_code == 404
    assert client.get(endpoint + '/preview?revision=1&download=true', headers=admin).status_code == 200
    for kind, payload in [
        ('identity', {'operational_status': 'closed'}),
        ('registration', {'status': 'expired', 'valid_until': '2020-01-01'}),
    ]:
        db.ecosystem_lifecycle_records.insert_one(
            {
                'dataset_id': 'one',
                'id': kind,
                'entity_id': 'SYN-CON-0',
                'record_type': kind,
                'effective_from': '2020-01-01',
                'recorded_at': '2020-01-01',
                'revision': 1,
                'payload': payload,
            }
        )
    snapshot = client.get(path + '/contractors/SYN-CON-0/lifecycle', headers=admin).json()
    assert len(snapshot['current']['reasons']) == 2
    db.settings.update_one({'_id': 'active_dataset_id'}, {'$set': {'value': 'other'}})
    assert client.get(endpoint, headers=admin).status_code == 404


def test_case_evidence_boundaries_and_transition_validation(db):
    sources(db)
    admin = actor()
    body = CaseCreate(contractor_id='SYN-CON-0', title='Evidence review', description='Synthetic observation')
    with pytest.raises(HTTPException):
        service.source_entity(db, 'one', 'unsupported', 'bad')
    with pytest.raises(HTTPException):
        service.source_entity(db, 'one', 'projects', 'missing')
    db.ecosystem_contracts.insert_one(
        {
            'dataset_id': 'one',
            'id': 'CONTRACT',
            'contractor_id': 'other',
            'project_id': 'PROJECT',
            'agency_id': 'AGENCY',
        }
    )
    db.ecosystem_government_organizations.insert_one({'dataset_id': 'one', 'id': 'AGENCY'})
    for changes in ({'contract_id': 'CONTRACT'}, {'contract_id': 'CONTRACT', 'agency_id': 'AGENCY'}):
        with pytest.raises(HTTPException):
            service.create_case(db, 'one', admin, body.model_copy(update=changes))
    db.ecosystem_invoices.insert_one({'dataset_id': 'one', 'id': 'INV', 'contractor_id': 'other'})
    with pytest.raises(HTTPException):
        service.create_case(db, 'one', admin, body.model_copy(update={'invoice_ids': ['INV']}))
    with pytest.raises(HTTPException):
        service.stamp(admin, date(9999, 1, 1))
    row = service.create_case(db, 'one', admin, body)

    def transition(status, **kwargs):
        return service.transition_case(
            db,
            'one',
            admin,
            row['id'],
            CaseTransition(
                expected_revision=row['revision'],
                to_status=status,
                note='Documented reason',
                **kwargs,
            ),
        )

    with pytest.raises(HTTPException):
        transition('closed')
    row = transition('assigned')
    row = transition('under_review')
    with pytest.raises(HTTPException):
        transition('findings_recorded')
    with pytest.raises(HTTPException):
        transition('findings_recorded', finding_type='confirmed_finding', recovery_paise=1)
    row = transition('response_requested')
    with pytest.raises(HTTPException):
        transition('response_received')
    row = transition('response_received', response='Supplied supporting documents')
    row = transition('findings_recorded', finding_type='exonerated')
    row = transition('resolved')
    row = transition('closed')
    reviewer = actor(Role.reviewer)
    with pytest.raises(HTTPException):
        service.transition_case(
            db,
            'one',
            reviewer,
            row['id'],
            CaseTransition(
                expected_revision=row['revision'],
                to_status='appealed',
                note='Appeal request',
            ),
        )


def test_document_invalid_revisions_and_duplicate_write(db):
    sources(db)
    admin = actor()
    body = DocumentCreate(
        entity_type='contractors',
        entity_id='SYN-CON-0',
        category='registration',
        title='Synthetic document',
        body='Evidence content',
        issue_date=date(2020, 1, 1),
    )
    with pytest.raises(HTTPException):
        service.create_document(
            db, 'one', admin, body.model_copy(update={'expiration_date': date(2019, 1, 1)})
        )
    row = service.create_document(db, 'one', admin, body)
    with pytest.raises(HTTPException) as duplicate:
        service.append(db, 'ecosystem_document_versions', row, admin, 'document.create')
    assert duplicate.value.status_code == 409
    for update in (
        {'expected_revision': 2, 'to_status': 'submitted'},
        {'expected_revision': 1, 'to_status': 'verified'},
        {'expected_revision': 1, 'to_status': 'submitted', 'corrected_body': 'Wrong phase'},
        {'expected_revision': 1, 'to_status': 'submitted', 'effective_date': date(2019, 1, 1)},
    ):
        with pytest.raises(HTTPException):
            service.transition_document(
                db, 'one', admin, row['id'], DocumentTransition(note='Review reason', **update)
            )
    assert service.source_entity(db, 'one', 'contractors', 'SYN-CON-0')['id'] == 'SYN-CON-0'


def test_failed_enrichment_remains_hidden_and_retries_verify_checksum(db):
    from app.government.lifecycle import JOB_NAME, enrich

    with pytest.raises(ValueError):
        enrich(db, 'missing')
    db.ecosystem_datasets.insert_one({'id': 'one', 'status': 'ready', 'manifest': {'synthetic': True}})
    db.ecosystem_contractors.insert_one(
        {
            'dataset_id': 'one',
            'id': 'SYN-CON-0',
            'name': 'Synthetic contractor',
            'establishment_date': '2000-01-01',
            'capacity_paise': 100,
        }
    )
    result = enrich(db, 'one')
    job = {'dataset_id': 'one', 'name': JOB_NAME}
    db.ecosystem_enrichment_jobs.update_one(job, {'$set': {'status': 'failed'}})
    assert latest_record(db, 'one', 'identity', 'SYN-CON-0') is None
    assert enrich(db, 'one')['counts'] == result['counts']
    db.ecosystem_enrichment_jobs.update_one(job, {'$set': {'status': 'failed'}})
    db.ecosystem_lifecycle_records.update_one(
        {'record_type': 'identity'}, {'$set': {'record_checksum': 'bad'}}
    )
    with pytest.raises(ValueError, match='differs'):
        enrich(db, 'one')
    assert db.ecosystem_enrichment_jobs.find_one(job)['status'] == 'failed'
    assert db.locks.count_documents({}) == 0
