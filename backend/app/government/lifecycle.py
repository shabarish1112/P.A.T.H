"""Historical lifecycle records and deterministic, published additive enrichment."""

import hashlib
import json
import uuid
from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

from pymongo.database import Database
from pymongo.errors import BulkWriteError

from app.government.history import historical_scope
from app.government.workflows import WATERMARK, initialize_workflows, visible_scope
from app.repositories.leases import LeaseRepository

JOB_NAME = 'level2-closure-v1'
RECORD_TYPES = (
    'identity',
    'registration',
    'ownership',
    'address',
    'financial_capacity',
    'capability',
    'equipment',
    'operations',
    'compliance',
    'person',
    'agency_organization',
    'project_status',
    'contract_amendment',
    'event',
)


def latest_record(
    db: Database[Any],
    dataset_id: str,
    record_type: str,
    entity_id: str,
    as_of: date | None = None,
    known_as_of: date | None = None,
) -> dict[str, Any] | None:
    query = visible_scope(db, dataset_id) | {'record_type': record_type, 'entity_id': entity_id}
    query.update(historical_scope(None, known_as_of))
    if as_of:
        query['effective_from'] = {'$lte': as_of.isoformat()}
    return db.ecosystem_lifecycle_records.find_one(
        query, {'_id': 0}, sort=[('effective_from', -1), ('revision', -1)]
    )


def initialize_lifecycle(db: Database[Any]) -> None:
    db.ecosystem_lifecycle_records.create_index([('dataset_id', 1), ('id', 1)], unique=True)
    db.ecosystem_lifecycle_records.create_index(
        [('dataset_id', 1), ('record_type', 1), ('entity_id', 1), ('effective_from', -1), ('revision', -1)]
    )
    db.ecosystem_lifecycle_records.create_index(
        [('dataset_id', 1), ('contractor_id', 1), ('record_type', 1), ('effective_from', 1), ('id', 1)]
    )
    db.ecosystem_enrichment_jobs.create_index([('dataset_id', 1), ('name', 1)], unique=True)
    initialize_workflows(db)


def make_record(
    dataset_id: str,
    record_type: str,
    entity_id: str,
    revision: int,
    day: str,
    payload: dict[str, Any],
    event: str,
    effective_to: str | None = None,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    identity = f'LIFE-{record_type}-{entity_id}-{revision}'
    return {
        'dataset_id': dataset_id,
        'id': identity,
        'record_type': record_type,
        'entity_id': entity_id,
        'contractor_id': entity_id if entity_id.startswith('SYN-CON-') else payload.get('contractor_id'),
        'revision': revision,
        'effective_from': day,
        'effective_to': effective_to,
        'recorded_at': recorded_at or day,
        'previous_version_id': f'LIFE-{record_type}-{entity_id}-{revision - 1}' if revision > 1 else None,
        'source_event_id': None,
        'change_reason': event,
        'changed_by': 'synthetic-lifecycle-engine',
        'verification_status': 'validated_within_simulation',
        'payload': payload,
        'synthetic': True,
        'enrichment_name': JOB_NAME,
    }


def record_series(
    dataset_id: str, kind: str, identity: str, states: list[tuple[str, dict[str, Any], str]]
) -> Iterator[dict[str, Any]]:
    for index, (day, payload, event) in enumerate(states):
        end = states[index + 1][0] if index + 1 < len(states) else None
        row = make_record(dataset_id, kind, identity, index + 1, day, payload, event, end)
        row['source_event_id'] = f'LIFE-event-{row["id"]}-1'
        yield row
        yield make_record(
            dataset_id,
            'event',
            row['id'],
            1,
            day,
            {
                'contractor_id': identity,
                'event_category': kind,
                'title': event.replace('_', ' ').capitalize(),
                'description': 'Synthetic lifecycle transition supported by the referenced state record.',
                'previous_state': states[index - 1][1] if index else None,
                'new_state': payload,
                'related_entity_type': kind,
                'related_entity_id': row['id'],
                'document_id': payload.get('document_id'),
            },
            event,
        )


def seeded_document(
    dataset_id: str,
    entity_type: str,
    entity_id: str,
    category: str,
    title: str,
    day: str,
    body: str,
    relations: dict[str, Any],
    access: str = 'public',
) -> dict[str, Any]:
    text = WATERMARK + '\n\n' + body
    return dict(
        dataset_id=dataset_id,
        id=f'SYN-DOC-{entity_type}-{entity_id}-{category}',
        revision=1,
        previous_revision=None,
        entity_type=entity_type,
        entity_id=entity_id,
        category=category,
        title=title,
        issue_date=day,
        effective_from=day,
        effective_to=None,
        recorded_at=day,
        status='verified',
        verification_status='verified_within_simulation',
        content_checksum=hashlib.sha256(text.encode()).hexdigest(),
        storage_reference='generated-on-demand',
        body=text,
        access_classification=access,
        issuing_authority='Synthetic records authority',
        synthetic=True,
        changed_by='synthetic-lifecycle-engine',
        enrichment_name=JOB_NAME,
        financial_year=f'{int(day[:4]) if day[5:7] >= "04" else int(day[:4]) - 1}',
        change_note='Generated from the linked canonical simulation record',
        **relations,
    )


def enrichment_records(db: Database[Any], dataset_id: str) -> Iterator[tuple[str, dict[str, Any]]]:
    first_contracts: dict[str, dict[str, Any]] = {}

    def jurisdiction_at(identity: str, day: str) -> str:
        if identity == 'PATH-GEO-24' and day < '2014-06-02':
            return 'PATH-GEO-01'
        if identity in ('PATH-GEO-33', 'PATH-GEO-34') and day < '2019-10-31':
            return 'PATH-GEO-JK-OLD'
        if identity == 'PATH-GEO-31' and day < '2020-01-26':
            return 'PATH-GEO-DNH-OLD'
        return identity

    for row in db.ecosystem_contracts.find({'dataset_id': dataset_id}, {'_id': 0}).sort('effective_from', 1):
        first_contracts.setdefault(row['contractor_id'], row)
    for index, contractor in enumerate(
        db.ecosystem_contractors.find({'dataset_id': dataset_id}, {'_id': 0}).sort('id', 1)
    ):
        identity = contractor['id']
        trajectory = index % 10
        start = max('2011-04-01', contractor['establishment_date'])
        current = {
            'name': contractor['name'],
            'entity_type': contractor.get('entity_type', 'synthetic_company'),
            'operational_status': 'active',
            'trajectory': (
                'stable',
                'expanding',
                'local',
                'regional',
                'national',
                'specialist',
                'distressed',
                'recovering',
                'dormant',
                'closed',
            )[trajectory],
        }
        states = [(start, current.copy(), 'business_establishment')]
        if trajectory == 1:
            current['name'] = contractor['name'] + ' Renewed'
            states.append(('2020-04-01', current.copy(), 'business_name_change'))
        if trajectory in (6, 7):
            current['financial_condition'] = 'distressed'
            states.append(('2020-04-01', current.copy(), 'financial_distress'))
            if trajectory == 7:
                current['financial_condition'] = 'recovered'
                states.append(('2023-04-01', current.copy(), 'financial_recovery'))
        if trajectory in (8, 9):
            current['operational_status'] = 'dormant' if trajectory == 8 else 'closed'
            states.append(
                ('2026-11-20', current.copy(), 'business_dormancy' if trajectory == 8 else 'business_closure')
            )
        for row in record_series(dataset_id, 'identity', identity, states):
            yield 'ecosystem_lifecycle_records', row
        person_id = f'SYN-PER-{identity.rsplit("-", 1)[-1]}'
        new_person = f'SYN-LIFE-PER-{identity}'
        yield (
            'ecosystem_lifecycle_records',
            make_record(
                dataset_id,
                'person',
                new_person,
                1,
                '2016-04-01',
                {'name': f'Synthetic successor for {identity}'},
                'director_appointment',
            ),
        )
        owners = [
            (start, {'owners': [{'person_id': person_id, 'basis_points': 10000}]}, 'proprietor_appointment')
        ]
        if trajectory in (1, 3, 4, 7):
            owners.append(
                (
                    '2018-04-01',
                    {
                        'owners': [
                            {'person_id': person_id, 'basis_points': 7000},
                            {'person_id': new_person, 'basis_points': 3000},
                        ]
                    },
                    'shareholding_transfer',
                )
            )
        for row in record_series(dataset_id, 'ownership', identity, owners):
            yield 'ecosystem_lifecycle_records', row
        registration = []
        for number, day in enumerate(('2011-04-01', '2016-04-01', '2021-04-01', '2026-04-01')):
            registration.append(
                (
                    day,
                    {
                        'status': 'active',
                        'contractor_class': 'SIM-III' if number < 2 else 'SIM-II',
                        'eligibility_limit_paise': contractor['capacity_paise'],
                        'valid_until': f'{int(day[:4]) + 5}-03-31',
                        'jurisdictions': sorted(
                            {jurisdiction_at(item, day) for item in contractor.get('operating_state_ids', [])}
                        ),
                        'policy_version': 'synthetic-registration-v1',
                        'policy_note': 'Simulation assumptions; no statutory threshold is asserted',
                    },
                    'initial_registration'
                    if number == 0
                    else 'registration_renewal'
                    if number != 2
                    else 'classification_upgrade',
                )
            )
        if trajectory in (8, 9):
            registration.append(
                (
                    '2026-11-20',
                    registration[-1][1]
                    | {'status': 'expired' if trajectory == 8 else 'cancelled', 'valid_until': '2026-11-19'},
                    'registration_expiration' if trajectory == 8 else 'registration_cancellation',
                )
            )
        for row in record_series(dataset_id, 'registration', identity, registration):
            yield 'ecosystem_lifecycle_records', row
        addresses = [
            (
                start,
                {
                    'location_id': contractor.get('registered_location_id'),
                    'state_id': contractor.get('registered_state_id'),
                    'office_type': 'registered',
                },
                'registered_office_recorded',
            )
        ]
        if trajectory in (1, 3, 4):
            home = contractor.get('current_registered_state_id', contractor.get('registered_state_id'))
            addresses.append(
                (
                    '2021-04-01',
                    {'location_id': f'{home}-LOC-10', 'state_id': home, 'office_type': 'registered'},
                    'registered_office_change',
                )
            )
        for row in record_series(dataset_id, 'address', identity, addresses):
            yield 'ecosystem_lifecycle_records', row
        capabilities: list[tuple[str, dict[str, Any]]] = [
            ('capability', {'work_categories': [contractor.get('sector')], 'engineers': 2 + index % 20}),
            (
                'equipment',
                {
                    'equipment_reference': f'SYN-EQUIP-{identity}',
                    'ownership': 'leased' if index % 2 else 'owned',
                },
            ),
            (
                'operations',
                {
                    'state_ids': sorted(
                        {jurisdiction_at(item, start) for item in contractor.get('operating_state_ids', [])}
                    ),
                    'segment': contractor.get('geographic_segment'),
                },
            ),
        ]
        for kind, payload in capabilities:
            for row in record_series(
                dataset_id,
                kind,
                identity,
                [
                    (start, payload, 'initial_' + kind),
                    (
                        '2022-04-01',
                        payload
                        | {'reviewed': True}
                        | (
                            {'state_ids': contractor.get('operating_state_ids', [])}
                            if kind == 'operations'
                            else {}
                        ),
                        kind + '_review',
                    ),
                ],
            ):
                yield 'ecosystem_lifecycle_records', row
        for category in ('registration', 'financial_audit', 'safety', 'tax'):
            status = 'pending_verification' if index % 7 == 0 else 'compliant'
            compliance = [
                (
                    start,
                    {
                        'category': category,
                        'status': 'not_applicable' if category == 'tax' else status,
                        'policy_version': 'synthetic-compliance-v1',
                        'requirement_description': (
                            'Review simulated supporting records; statutory applicability is unverified'
                        ),
                        'applicability': 'simulation_assumption',
                        'state_id': contractor.get('registered_state_id'),
                        'verification_authority': 'Synthetic records authority',
                    },
                    'compliance_assessment',
                )
            ]
            if category == 'tax':
                compliance.append(
                    (
                        '2017-07-01',
                        compliance[0][1] | {'status': 'pending_verification'},
                        'tax_registration_review',
                    )
                )
            if category == 'registration' and trajectory in (8, 9):
                compliance.append(
                    (
                        '2026-11-20',
                        compliance[0][1] | {'status': 'expired', 'valid_until': '2026-11-19'},
                        'credential_expiration',
                    )
                )
            for row in record_series(dataset_id, 'compliance', identity + ':' + category, compliance):
                row['contractor_id'] = identity
                if row['record_type'] == 'event':
                    row['payload']['contractor_id'] = identity
                yield 'ecosystem_lifecycle_records', row
        relations = {'contractor_id': identity}
        for category in (
            'incorporation',
            'registration',
            'ownership',
            'technical_qualification',
            'equipment',
        ):
            yield (
                'ecosystem_document_versions',
                seeded_document(
                    dataset_id,
                    'contractors',
                    identity,
                    category,
                    f'Synthetic {category} record for {identity}',
                    start,
                    (
                        f'Contractor: {contractor["name"]}\nReference: {identity}\n'
                        'This is a simulation record, not verification of a real business.'
                    ),
                    relations,
                ),
            )
        contract = first_contracts.get(identity)
        if contract:
            relations = {
                field: contract[field] for field in ('contractor_id', 'agency_id', 'project_id', 'id')
            }
            relations['contract_id'] = relations.pop('id')
            relations['state_id'] = contract.get('state_id')
            relations['district_id'] = contract.get('district_id')
            for category in ('agreement', 'work_order', 'performance_security'):
                yield (
                    'ecosystem_document_versions',
                    seeded_document(
                        dataset_id,
                        'contracts',
                        contract['id'],
                        category,
                        f'Synthetic {category} for {contract["id"]}',
                        contract['effective_from'],
                        (
                            f'Agreement reference: {contract["id"]}\n'
                            f'Approved amount (paise): {contract["approved_paise"]}\nContractor: {identity}\n'
                            'Authority and conditions are synthetic simulation assumptions.'
                        ),
                        relations,
                        'restricted' if category == 'performance_security' else 'public',
                    ),
                )
            if index % 10 == 0:
                case_day = max(
                    date(2024, 4, 1), date.fromisoformat(contract['effective_from']) + timedelta(days=60)
                ).isoformat()
                case = dict(
                    dataset_id=dataset_id,
                    id=f'SYN-CASE-{identity}',
                    revision=1,
                    previous_revision=None,
                    category='audit_observation',
                    title=f'Synthetic verification follow-up for {identity}',
                    description=(
                        'An unresolved simulated records-verification observation. '
                        'No violation has been determined.'
                    ),
                    status='open',
                    finding_type='observation',
                    assigned_to=None,
                    exposure_paise=0,
                    recovery_paise=0,
                    evidence_ids=[f'SYN-DOC-contracts-{contract["id"]}-agreement'],
                    invoice_ids=[],
                    transaction_ids=[],
                    initiating_authority='Synthetic audit authority',
                    effective_from=case_day,
                    effective_to=None,
                    recorded_at=case_day,
                    synthetic=True,
                    enrichment_name=JOB_NAME,
                    changed_by='synthetic-lifecycle-engine',
                    change_note='Observation opened',
                    **relations,
                )
                yield 'ecosystem_case_versions', case
    for statement in db.ecosystem_contractor_financials.find(
        {'dataset_id': dataset_id}, {'_id': 0}
    ).batch_size(500):
        identity = statement['contractor_id']
        day = statement['effective_from']
        payload = {
            field: statement.get(field)
            for field in (
                'assets_paise',
                'liabilities_paise',
                'equity_paise',
                'working_capital_paise',
                'cash_paise',
                'receivables_paise',
                'revenue_paise',
                'profit_paise',
            )
        }
        payload.update(
            capacity_paise=statement['assets_paise'],
            solvency_paise=statement['equity_paise'],
            source_financial_statement_id=statement['id'],
            capacity_note='Analytical balance-sheet capacity; separate from simulated tender credit limits',
        )
        yield (
            'ecosystem_lifecycle_records',
            make_record(
                dataset_id,
                'financial_capacity',
                identity,
                int(statement['financial_year'][:4]) - 2010,
                day,
                payload,
                'financial_statement_publication',
            ),
        )
        yield (
            'ecosystem_document_versions',
            seeded_document(
                dataset_id,
                'financials',
                statement['id'],
                'financial_statement',
                f'Synthetic financial statement {statement["financial_year"]}',
                day,
                'Annual/interim simulation financial statement\n'
                + json.dumps(statement, sort_keys=True, indent=2),
                {'contractor_id': identity},
            ),
        )


def enrich(db: Database[Any], dataset_id: str) -> dict[str, Any]:
    if not db.ecosystem_datasets.find_one({'id': dataset_id, 'status': 'ready', 'manifest.synthetic': True}):
        raise ValueError('A ready synthetic government dataset is required')
    initialize_lifecycle(db)
    old = db.ecosystem_enrichment_jobs.find_one({'dataset_id': dataset_id, 'name': JOB_NAME})
    if old and old['status'] == 'ready':
        return {key: value for key, value in old.items() if key != '_id'}
    owner = uuid.uuid4().hex
    lease = LeaseRepository(db)
    lease_name = f'enrichment:{dataset_id}'
    if not lease.acquire(lease_name, owner, 3600):
        raise ValueError('An enrichment job already owns this dataset')
    db.ecosystem_enrichment_jobs.update_one(
        {'dataset_id': dataset_id, 'name': JOB_NAME},
        {'$set': {'status': 'building', 'completed': 0}},
        upsert=True,
    )
    counts: dict[str, int] = {}
    batches: dict[str, list[dict[str, Any]]] = {}

    def flush(collection: str) -> None:
        batch = batches[collection]
        if not batch:
            return
        try:
            db[collection].insert_many(batch, ordered=False)
        except BulkWriteError as error:
            if any(
                item['code'] != 11000 for item in error.details.get('writeErrors', [])
            ) or error.details.get('writeConcernErrors'):
                raise
            for row in batch:
                existing = db[collection].find_one(
                    {
                        'dataset_id': dataset_id,
                        'id': row['id'],
                        **(
                            {'revision': row['revision']}
                            if collection != 'ecosystem_lifecycle_records'
                            else {}
                        ),
                    }
                )
                if not existing or existing.get('record_checksum') != row['record_checksum']:
                    raise ValueError(
                        'A previous enrichment record differs; use a new migration name'
                    ) from error
        counts[collection] = counts.get(collection, 0) + len(batch)
        db.ecosystem_enrichment_jobs.update_one(
            {'dataset_id': dataset_id, 'name': JOB_NAME}, {'$set': {'completed': sum(counts.values())}}
        )
        batches[collection] = []

    try:
        for collection, row in enrichment_records(db, dataset_id):
            row['record_checksum'] = hashlib.sha256(
                json.dumps(row, sort_keys=True, default=str).encode()
            ).hexdigest()
            batches.setdefault(collection, []).append(row)
            if len(batches[collection]) >= 500:
                flush(collection)
        for collection in batches:
            flush(collection)
        for collection, count in counts.items():
            if (
                db[collection].count_documents({'dataset_id': dataset_id, 'enrichment_name': JOB_NAME})
                != count
            ):
                raise ValueError('Enrichment count reconciliation failed')
        validation = validate_enrichment(db, dataset_id)
        result = {
            'status': 'ready',
            'counts': counts,
            'completed': sum(counts.values()),
            'validation': validation,
        }
        db.ecosystem_enrichment_jobs.update_one(
            {'dataset_id': dataset_id, 'name': JOB_NAME}, {'$set': result}
        )
        return result | {'dataset_id': dataset_id, 'name': JOB_NAME}
    except Exception:
        db.ecosystem_enrichment_jobs.update_one(
            {'dataset_id': dataset_id, 'name': JOB_NAME}, {'$set': {'status': 'failed'}}
        )
        raise
    finally:
        lease.release(lease_name, owner)


def validate_enrichment(db: Database[Any], dataset_id: str) -> dict[str, int]:
    """Reject broken temporal states or evidence before publishing the additive job."""
    scope = {'dataset_id': dataset_id, 'enrichment_name': JOB_NAME}
    checked = 0
    for row in db.ecosystem_lifecycle_records.find(scope, {'_id': 0}).batch_size(500):
        checked += 1
        if row['effective_to'] and row['effective_to'] <= row['effective_from']:
            raise ValueError('Invalid lifecycle validity interval')
        if (
            row['record_type'] == 'ownership'
            and sum(owner['basis_points'] for owner in row['payload']['owners']) != 10000
        ):
            raise ValueError('Ownership does not total 100 percent')
        if (
            row['record_type'] == 'identity'
            and row['payload']['operational_status'] != 'active'
            and db.ecosystem_contracts.find_one(
                {
                    'dataset_id': dataset_id,
                    'contractor_id': row['entity_id'],
                    'effective_from': {'$gte': row['effective_from']},
                }
            )
        ):
            raise ValueError('An inactive contractor has a later award')
        if row['source_event_id'] and not db.ecosystem_lifecycle_records.find_one(
            {
                'dataset_id': dataset_id,
                'id': row['source_event_id'],
            },
            {'_id': 1},
        ):
            raise ValueError('Missing lifecycle source event')
    documents = 0
    from app.government.workflows import checked_content

    for row in db.ecosystem_document_versions.find(scope, {'_id': 0}).batch_size(500):
        checked_content(row)
        documents += 1
    return {'lifecycle_records_checked': checked, 'document_checksums_checked': documents}
