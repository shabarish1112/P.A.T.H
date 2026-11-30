"""Deterministic national enrichment of a preserved JSONL ecosystem dataset."""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from app.government.geography import curated_regions

EXTRA_COLLECTIONS = ('geographic_regions', 'contractor_addresses', 'project_locations')


def migrate_national(source: Path, output: Path) -> dict:
    baseline = json.loads((source / 'manifest.json').read_text())
    output.mkdir(parents=True, exist_ok=False)

    def rows(name: str) -> Iterator[dict[str, Any]]:
        with (source / f'{name}.jsonl').open(encoding='utf-8') as handle:
            yield from (json.loads(line) for line in handle)

    regions = curated_regions()
    for row in regions:
        row.update(
            geographic_id=row['id'],
            parent_geographic_id='PATH-GEO-IN',
            state_id=row['id'],
            district_id=None,
            source_type='curated',
            source_reference=row['reference_source'],
            recorded_at='2011-04-01',
            is_synthetic=False,
        )
        row['effective_from'] = row['effective_from'] or '2011-04-01'
    region_by_id = {row['id']: row for row in regions}
    legacy = [
        ('PATH-GEO-JK-OLD', 'Jammu and Kashmir (former state)', '2019-10-31', 'state'),
        ('PATH-GEO-DNH-OLD', 'Dadra and Nagar Haveli', '2020-01-26', 'union_territory'),
        ('PATH-GEO-DD-OLD', 'Daman and Diu', '2020-01-26', 'union_territory'),
    ]
    for identity, name, end, kind in legacy:
        regions.append(
            {
                'id': identity,
                'geographic_id': identity,
                'name': name,
                'entity_type': kind,
                'parent_geographic_id': 'PATH-GEO-IN',
                'state_id': identity,
                'district_id': None,
                'source_type': 'curated',
                'source_reference': 'Selected historical references in GEOGRAPHIC_REFERENCE_SOURCES.md',
                'verification_status': 'curated_historical_reference',
                'effective_from': '2011-04-01',
                'effective_to': end,
                'recorded_at': '2011-04-01',
                'is_synthetic': False,
            }
        )

    def at(identity: str, day: str) -> str:
        row = region_by_id[identity]
        if day >= row['effective_from']:
            return identity
        if row['name'] == 'Telangana':
            return 'PATH-GEO-01'
        if row['name'] in ('Jammu and Kashmir', 'Ladakh'):
            return 'PATH-GEO-JK-OLD'
        return 'PATH-GEO-DNH-OLD'

    locations = []
    for region in regions:
        for index in range(60):
            kind = 'district' if index < 9 else 'city' if index < 24 else 'village'
            identity = f'{region["id"]}-LOC-{index}'
            district = f'{region["id"]}-LOC-{index % 9}'
            locations.append(
                {
                    'id': identity,
                    'geographic_id': identity,
                    'entity_type': kind,
                    'name': f'Synthetic {kind} {region["name"]} {index}',
                    'parent_geographic_id': region['id'] if kind == 'district' else district,
                    'state_id': region['id'],
                    'district_id': None if kind == 'district' else district,
                    'source_type': 'synthetic',
                    'source_reference': 'PATH national migration v1',
                    'verification_status': 'synthetic_demonstration',
                    'is_synthetic': True,
                    'effective_from': region['effective_from'],
                    'effective_to': region['effective_to'],
                    'recorded_at': region['effective_from'],
                }
            )
    contractors = {row['id']: row for row in rows('contractors')}
    for index, row in enumerate(contractors.values()):
        home = regions[index % 36]['id']
        segment = (
            'local'
            if index % 100 < 55
            else 'regional'
            if index % 100 < 85
            else 'multi_state'
            if index % 100 < 97
            else 'national'
        )
        span = (
            1 if segment == 'local' else 3 if segment == 'regional' else 8 if segment == 'multi_state' else 36
        )
        operating = [regions[(index + j) % 36]['id'] for j in range(span)]
        row['establishment_date'] = row['effective_from']
        row['effective_from'] = '2011-04-01'
        row.update(
            registered_state_id=at(home, '2011-04-01'),
            current_registered_state_id=home,
            registered_location_id=f'{at(home, "2011-04-01")}-LOC-9',
            operating_state_ids=operating,
            geographic_segment=segment,
            registration_status='active',
            entity_type='synthetic_private_company',
            capacity_paise=max(row['capacity_paise'], 10**10),
            capacity_basis='synthetic migration qualification assumption',
        )
    projects = {row['id']: row for row in rows('projects')}
    for index, row in enumerate(projects.values()):
        contractor = contractors[f'SYN-CON-{index % len(contractors)}']
        current = contractor['operating_state_ids'][
            (index // len(contractors)) % len(contractor['operating_state_ids'])
        ]
        state = at(current, row['effective_from'])
        location_index = 9 + index % 51
        agency_number = int(current.rsplit('-', 1)[-1]) - 1 + 36 * ((index // 36) % 13)
        row.update(
            state_id=state,
            current_state_id=current,
            district_id=f'{state}-LOC-{index % 9}',
            location_id=f'{state}-LOC-{location_index}',
            rural_urban='rural' if location_index >= 24 else 'urban',
            agency_id=f'SYN-AG-{agency_number}',
            department_id=f'SYN-DEPT-{agency_number % 216}',
            contractor_id=contractor['id'],
        )
        # A site's district follows its canonical location, not an independent random assignment.
        row['district_id'] = f'{state}-LOC-{location_index % 9}'
    financial_activity: dict[tuple[str, int], dict[str, int]] = {}

    def fy(day: str) -> int:
        year = int(day[:4])
        return year if day[5:7] >= '04' else year - 1

    for invoice in rows('invoices'):
        key = (invoice['contractor_id'], fy(invoice['effective_from']))
        activity = financial_activity.setdefault(
            key, {'revenue': 0, 'net': 0, 'deductions': 0, 'receipts': 0}
        )
        activity['revenue'] += invoice['gross_paise']
        activity['net'] += invoice['net_paise']
        activity['deductions'] += invoice['deductions_paise']
    for payment in rows('payments'):
        key = (payment['contractor_id'], fy(payment['effective_from']))
        activity = financial_activity.setdefault(
            key, {'revenue': 0, 'net': 0, 'deductions': 0, 'receipts': 0}
        )
        activity['receipts'] += payment['amount_paise']
    financial_state: dict[str, dict[str, int]] = {}

    def source_rows(collection: str) -> Iterator[dict[str, Any]]:
        for row in rows(collection):
            yield row
            if collection == 'contractor_financials' and row['financial_year'].startswith('2025-'):
                yield row | {
                    'id': row['id'].replace('2025', '2026'),
                    'financial_year': '2026-27',
                    'effective_from': baseline['cutoff'],
                    'statement_status': 'interim',
                }

    names = list(baseline['collections']) + list(EXTRA_COLLECTIONS)
    counts = {}
    for collection in names:
        digest = hashlib.sha256()
        count = 0
        with (output / f'{collection}.jsonl').open('wb') as handle:

            def write(row: dict[str, Any], digest: Any = digest) -> None:
                nonlocal count
                row = dict(row)
                row.setdefault('recorded_at', row['effective_from'])
                row.setdefault('synthetic', True)
                row['source_version_id'] = row.get('id')
                payload = (json.dumps(row, sort_keys=True) + '\n').encode()
                handle.write(payload)
                digest.update(payload)
                count += 1

            if collection == 'geographic_regions':
                write(
                    {
                        'id': 'PATH-GEO-IN',
                        'geographic_id': 'PATH-GEO-IN',
                        'name': 'India',
                        'entity_type': 'country',
                        'parent_geographic_id': None,
                        'state_id': None,
                        'district_id': None,
                        'source_type': 'curated',
                        'source_reference': 'https://lgdirectory.gov.in/',
                        'verification_status': 'curated',
                        'effective_from': '2011-04-01',
                        'effective_to': None,
                        'is_synthetic': False,
                    }
                )
                for row in regions + locations:
                    write(row)
            elif collection == 'government_organizations':
                for i in range(216):
                    state = regions[i % 36]['id']
                    write(
                        {
                            'id': f'SYN-DEPT-{i}',
                            'name': f'Synthetic Department {i}',
                            'organization_type': 'department',
                            'government_level': 'union' if i < 12 else 'state' if i % 3 else 'local',
                            'current_state_id': state,
                            'state_id': at(state, '2011-04-01'),
                            'effective_from': '2011-04-01',
                            'jurisdiction_basis': 'synthetic service-area assumption',
                        }
                    )
                for i in range(500):
                    state = regions[i % 36]['id']
                    write(
                        {
                            'id': f'SYN-AG-{i}',
                            'name': f'Synthetic Executing Agency {i}',
                            'organization_type': 'executing_agency',
                            'government_level': 'local' if i % 3 == 0 else 'state',
                            'parent_department': f'SYN-DEPT-{i % 216}',
                            'state_id': at(state, '2011-04-01'),
                            'current_state_id': state,
                            'effective_from': '2011-04-01',
                        }
                    )
            elif collection == 'contractor_addresses':
                for row in contractors.values():
                    write(
                        {
                            'id': f'{row["id"]}-ADDRESS-1',
                            'contractor_id': row['id'],
                            'location_id': row['registered_location_id'],
                            'state_id': row['registered_state_id'],
                            'effective_from': '2011-04-01',
                            'effective_to': None,
                            'address_type': 'registered',
                        }
                    )
            elif collection == 'project_locations':
                for row in projects.values():
                    write(
                        {
                            'id': f'{row["id"]}-LOCATION',
                            'project_id': row['id'],
                            'state_id': row['state_id'],
                            'district_id': row['district_id'],
                            'location_id': row['location_id'],
                            'allocation_percent': 100,
                            'effective_from': row['effective_from'],
                        }
                    )
            else:
                for row in source_rows(collection):
                    if collection == 'contractor_financials':
                        key = (row['contractor_id'], int(row['financial_year'][:4]))
                        activity = financial_activity.get(
                            key, {'revenue': 0, 'net': 0, 'deductions': 0, 'receipts': 0}
                        )
                        opening = financial_state.get(
                            row['contractor_id'],
                            {
                                'equity': row['opening_equity_paise'],
                                'cash': row['opening_equity_paise'] + row['liabilities_paise'],
                                'receivables': 0,
                            },
                        )
                        private = row['revenue_paise']
                        revenue = private + activity['revenue']
                        operating = revenue * 9 // 10
                        expenses = operating + activity['deductions']
                        profit = revenue - expenses
                        receivables = opening['receivables'] + activity['net'] - activity['receipts']
                        cash = opening['cash'] + private + activity['receipts'] - operating
                        equity = opening['equity'] + profit
                        row.update(
                            opening_equity_paise=opening['equity'],
                            opening_cash_paise=opening['cash'],
                            opening_receivables_paise=opening['receivables'],
                            government_revenue_paise=activity['revenue'],
                            private_revenue_paise=private,
                            revenue_paise=revenue,
                            recognized_net_claims_paise=activity['net'],
                            government_receipts_paise=activity['receipts'],
                            operating_expenses_paise=operating,
                            withholding_expenses_paise=activity['deductions'],
                            expenses_paise=expenses,
                            profit_paise=profit,
                            equity_paise=equity,
                            assets_paise=equity + row['liabilities_paise'],
                            cash_paise=cash,
                            receivables_paise=receivables,
                            current_assets_paise=cash + receivables,
                            working_capital_paise=cash + receivables - row['liabilities_paise'],
                            revenue_basis=(
                                'synthetic certified-invoice accrual; private revenue simulated; '
                                'withholding expensed assumption'
                            ),
                        )
                        financial_state[row['contractor_id']] = {
                            'equity': equity,
                            'cash': cash,
                            'receivables': receivables,
                        }
                    if collection == 'contractors':
                        row = contractors[row['id']]
                    if collection == 'projects':
                        row = projects[row['id']]
                    if collection == 'tender_bids':
                        project = projects[row['tender_id'].replace('SYN-TND-', 'SYN-PRJ-')]
                        row['project_id'] = project['id']
                        if row['status'] != 'awarded':
                            eligible = [
                                candidate
                                for candidate in contractors.values()
                                if project['current_state_id'] in candidate['operating_state_ids']
                                and candidate['id'] != project['contractor_id']
                            ]
                            row['contractor_id'] = eligible[
                                int(row['id'].rsplit('-', 1)[-1]) % len(eligible)
                            ]['id']
                        row['eligibility_basis'] = (
                            'synthetic operating reach and capacity; statutory thresholds unverified'
                        )
                    if row.get('project_id') in projects:
                        project = projects[row['project_id']]
                        row.update(
                            {
                                key: project[key]
                                for key in (
                                    'state_id',
                                    'current_state_id',
                                    'district_id',
                                    'location_id',
                                    'agency_id',
                                    'department_id',
                                )
                            }
                        )
                        geographic_state = at(project['current_state_id'], row['effective_from'])
                        row['state_id'] = geographic_state
                        row['district_id'] = (
                            geographic_state + '-LOC-' + project['district_id'].rsplit('-LOC-', 1)[-1]
                        )
                        row['location_id'] = (
                            geographic_state + '-LOC-' + project['location_id'].rsplit('-LOC-', 1)[-1]
                        )
                    if row.get('contractor_id') and row['effective_from'] < '2011-04-01':
                        row['source_effective_from'] = row['effective_from']
                        row['effective_from'] = '2011-04-01'
                        row['recorded_at'] = '2011-04-01'
                    if collection == 'contractor_versions':
                        contractor = contractors[row['contractor_id']]
                        row.update(
                            name=contractor['name'],
                            registered_state_id=contractor['registered_state_id'],
                            operating_state_ids=list(
                                dict.fromkeys(
                                    at(state, '2011-04-01') for state in contractor['operating_state_ids']
                                )
                            ),
                            operational_status='active',
                        )
                        row['effective_to'] = '2019-04-01'
                        write(row)
                        write(
                            row
                            | {
                                'id': row['id'] + '-2',
                                'previous_version_id': row['id'],
                                'version_number': 2,
                                'effective_from': '2019-04-01',
                                'recorded_at': '2019-04-01',
                                'operating_state_ids': [
                                    at(state, '2019-04-01') for state in contractor['operating_state_ids']
                                ],
                                'change_reason': 'synthetic geographic expansion',
                                'effective_to': '2020-01-26',
                            }
                        )
                        write(
                            row
                            | {
                                'id': row['id'] + '-3',
                                'previous_version_id': row['id'] + '-2',
                                'version_number': 3,
                                'effective_from': '2020-01-26',
                                'recorded_at': '2020-01-26',
                                'effective_to': None,
                                'operating_state_ids': contractor['operating_state_ids'],
                                'change_reason': 'synthetic current-jurisdiction alignment',
                            }
                        )
                        continue
                    write(row)
        counts[collection] = {'count': count, 'sha256': digest.hexdigest()}
    manifest = baseline | {
        'schema_version': 3,
        'collections': counts,
        'config': baseline['config'] | {'agency_count': 500, 'department_count': 216},
        'lineage': {
            'source_manifest_sha256': hashlib.sha256((source / 'manifest.json').read_bytes()).hexdigest(),
            'source_directory': str(source),
            'migration': 'national-v1',
            'reasons': [
                'representative geography',
                'synthetic jurisdiction expansion',
                'historical identity versions',
            ],
        },
        'status': 'generated',
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest
