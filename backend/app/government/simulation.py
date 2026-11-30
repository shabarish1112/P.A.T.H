"""Deterministic, streamed procurement simulation. Monetary fields are integer paise."""

from __future__ import annotations

import hashlib
import json
import random
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from typing import Any

DEFAULT_CONFIG = {
    'contractor_count': 1000,
    'agency_count': 75,
    'historical_years': 15,
    'project_target': 5000,
    'bid_target': 40000,
    'invoice_target': 80000,
    'transaction_target': 200000,
    'anomalous_transaction_prevalence': 0.005,
}
COLLECTIONS = (
    'government_organizations',
    'contractors',
    'contractor_versions',
    'persons',
    'ownership_relationships',
    'contractor_credentials',
    'contractor_financials',
    'government_schemes',
    'projects',
    'tenders',
    'tender_bids',
    'contracts',
    'budget_allocations',
    'fund_releases',
    'measurement_entries',
    'project_inspections',
    'invoices',
    'payments',
    'payment_allocations',
    'financial_transactions',
    'contractor_events',
    'documents',
    'anomaly_ground_truth',
)
SECTORS = (
    'highways',
    'district roads',
    'rural roads',
    'bridges',
    'offices',
    'hospitals',
    'health centres',
    'schools',
    'colleges',
    'universities',
    'drinking water',
    'sewage',
    'drainage',
    'canals',
    'reservoirs',
    'housing',
    'waste management',
    'substations',
    'street lighting',
    'solar',
    'public transport',
    'markets',
    'IT infrastructure',
    'disaster management',
    'urban amenities',
)


def simulate(output: Path, config: dict, seed: int = 20261126, cutoff: date = date(2026, 11, 26)) -> dict:
    cfg = DEFAULT_CONFIG | config
    for key in DEFAULT_CONFIG:
        value = cfg[key]
        if key == 'anomalous_transaction_prevalence':
            if not isinstance(value, (int, float)) or not 0 <= value <= 1:
                raise ValueError('Anomaly prevalence must be between zero and one')
        elif type(value) is not int or value < 1:
            raise ValueError(f'{key} must be a positive integer')
    c, a, p, b, inv, tx = (
        cfg[k]
        for k in (
            'contractor_count',
            'agency_count',
            'project_target',
            'bid_target',
            'invoice_target',
            'transaction_target',
        )
    )
    if b < p or inv < p or tx < inv or c < 2 or cfg['historical_years'] > 100:
        raise ValueError(
            'Need >=2 contractors and bids/invoices >= projects, transactions >= invoices, years <=100'
        )
    start = date(cutoff.year - cfg['historical_years'], 4, 1)
    if (cutoff - start).days < 240:
        raise ValueError('Simulation period too short')
    rng = random.Random(seed)  # noqa: S311 -- reproducible simulation, no secrets
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    handles = {name: (output / f'{name}.jsonl').open('wb') for name in COLLECTIONS}
    counts: Counter = Counter()
    hashes = {name: hashlib.sha256() for name in COLLECTIONS}

    def emit(collection: str, identity: str, day: date, **fields: Any) -> None:
        if day > cutoff:
            raise ValueError('Future event')
        row = dict(id=identity, synthetic=True, effective_from=day.isoformat(), **fields)
        payload = (json.dumps(row, sort_keys=True) + '\n').encode()
        handles[collection].write(payload)
        hashes[collection].update(payload)
        counts[collection] += 1

    anomalies = set(rng.sample(range(tx), round(tx * cfg['anomalous_transaction_prevalence'])))
    try:
        for i in range(a):
            emit(
                'government_organizations',
                f'SYN-AG-{i}',
                start,
                name=f'Synthetic Karnataka Agency {i:03d}',
                organization_type='engineering_division',
                parent_department=f'SYN-DEPT-{i % 20}',
                state='Karnataka',
            )
        for i in range(20):
            emit(
                'government_organizations',
                f'SYN-DEPT-{i}',
                start,
                name=f'Synthetic Department {i:02d}',
                organization_type='department',
            )
            emit(
                'government_schemes',
                f'SYN-SCH-{i}',
                start,
                name=f'Synthetic Programme {i:02d}',
                department_id=f'SYN-DEPT-{i}',
            )
        established = []
        for i in range(c):
            day = start - timedelta(days=rng.randint(1, 3650))
            established.append(day)
            capacity = rng.choices([10**8, 5 * 10**8, 2 * 10**9, 10**10, 5 * 10**10], [45, 30, 15, 8, 2])[0]
            emit(
                'contractors',
                f'SYN-CON-{i}',
                day,
                name=f'Synthetic Contractor {i:05d}',
                capacity_paise=capacity,
                email=f'contractor-{i}@example.com',
                sector=SECTORS[i % 25],
            )
            emit('persons', f'SYN-PER-{i}', day, name=f'Synthetic Owner {i:05d}')
            emit(
                'ownership_relationships',
                f'SYN-OWN-{i}',
                day,
                contractor_id=f'SYN-CON-{i}',
                person_id=f'SYN-PER-{i}',
                ownership_percent=100,
            )
            emit(
                'contractor_versions',
                f'SYN-CV-{i}',
                day,
                contractor_id=f'SYN-CON-{i}',
                version_number=1,
                effective_to=None,
                recorded_at=day.isoformat(),
                previous_version_id=None,
                change_reason='establishment',
                changed_by='synthetic-generator',
            )
            emit('contractor_events', f'SYN-EVT-{i}', day, contractor_id=f'SYN-CON-{i}', event='established')
            emit(
                'contractor_credentials',
                f'SYN-CRED-{i}',
                start,
                contractor_id=f'SYN-CON-{i}',
                credential_type='simulation_enlistment',
                token=f'SYN-ENLIST-{i}',
                policy='synthetic assumptions; no statutory thresholds',
                expires_on=cutoff.isoformat(),
            )
            equity = capacity // 2
            for year in range(start.year, cutoff.year):
                profit = rng.randint(1, 10) * capacity // 100
                opening = equity
                equity += profit
                emit(
                    'contractor_financials',
                    f'SYN-FIN-{i}-{year}',
                    date(year + 1, 3, 31),
                    contractor_id=f'SYN-CON-{i}',
                    financial_year=f'{year}-{(year + 1) % 100:02d}',
                    opening_equity_paise=opening,
                    equity_paise=equity,
                    liabilities_paise=capacity // 4,
                    assets_paise=equity + capacity // 4,
                    revenue_paise=profit * 10,
                    expenses_paise=profit * 9,
                    profit_paise=profit,
                    revenue_basis=(
                        'synthetic private-sector revenue; '
                        'government revenue not recognized in this foundation'
                    ),
                )
        payment_no = invoice_no = bid_no = 0
        for i in range(p):
            contractor = i % c
            agency = i % a
            day = start + timedelta(days=rng.randrange((cutoff - start).days - 200))
            award = day + timedelta(days=60)
            invoice_count = inv // p + (i < inv % p)
            budget = invoice_count * 10**7
            refs = {
                'project_id': f'SYN-PRJ-{i}',
                'contractor_id': f'SYN-CON-{contractor}',
                'agency_id': f'SYN-AG-{agency}',
            }
            emit(
                'projects',
                refs['project_id'],
                day,
                name=f'Synthetic {SECTORS[i % 25]} project {i}',
                agency_id=refs['agency_id'],
                scheme_id=f'SYN-SCH-{agency % 20}',
                sector=SECTORS[i % 25],
                sanctioned_paise=budget,
                status='active',
            )
            emit(
                'budget_allocations', f'SYN-BUD-{i}', day, project_id=refs['project_id'], amount_paise=budget
            )
            emit(
                'fund_releases',
                f'SYN-FUND-{i}',
                award,
                budget_allocation_id=f'SYN-BUD-{i}',
                project_id=refs['project_id'],
                amount_paise=budget,
                accounting_type='internal_transfer',
            )
            emit(
                'tenders',
                f'SYN-TND-{i}',
                day + timedelta(days=10),
                project_id=refs['project_id'],
                agency_id=refs['agency_id'],
                methodology='lowest_qualified_bid',
                policy_version='synthetic-v1',
            )
            bid_count = b // p + (i < b % p)
            for rank in range(bid_count):
                bidder = (contractor + rank) % c
                emit(
                    'tender_bids',
                    f'SYN-BID-{bid_no}',
                    day + timedelta(days=30),
                    tender_id=f'SYN-TND-{i}',
                    contractor_id=f'SYN-CON-{bidder}',
                    quoted_paise=budget + rank * 10000,
                    status='awarded' if rank == 0 else 'unsuccessful',
                )
                bid_no += 1
            emit(
                'contracts',
                f'SYN-CTR-{i}',
                award,
                **refs,
                tender_id=f'SYN-TND-{i}',
                winning_bid_id=f'SYN-BID-{bid_no - bid_count}',
                approved_paise=budget,
            )
            for j in range(invoice_count):
                issued = award + timedelta(days=20 + j)
                parts = tx // inv + (invoice_no < tx % inv)
                gross = 1000000 + rng.randrange(100000)
                deductions = gross // 10
                net = gross - deductions
                emit(
                    'project_inspections',
                    f'SYN-INSP-{invoice_no}',
                    issued,
                    **refs,
                    contract_id=f'SYN-CTR-{i}',
                    result='accepted',
                )
                emit(
                    'measurement_entries',
                    f'SYN-MEAS-{invoice_no}',
                    issued,
                    **refs,
                    contract_id=f'SYN-CTR-{i}',
                    inspection_id=f'SYN-INSP-{invoice_no}',
                    quantity=1,
                    unit='milestone',
                    rate_paise=gross,
                    certified_paise=gross,
                )
                emit(
                    'invoices',
                    f'SYN-INV-{invoice_no}',
                    issued,
                    **refs,
                    contract_id=f'SYN-CTR-{i}',
                    measurement_id=f'SYN-MEAS-{invoice_no}',
                    gross_paise=gross,
                    deductions_paise=deductions,
                    net_paise=net,
                )
                for part in range(parts):
                    paid = issued + timedelta(days=5 + part)
                    amount = net // parts + (part < net % parts)
                    payment_id = f'SYN-PAY-{payment_no}'
                    emit(
                        'payments',
                        payment_id,
                        paid,
                        **refs,
                        contract_id=f'SYN-CTR-{i}',
                        invoice_id=f'SYN-INV-{invoice_no}',
                        amount_paise=amount,
                        status='settled',
                    )
                    emit(
                        'payment_allocations',
                        f'SYN-ALLOC-{payment_no}',
                        paid,
                        payment_id=payment_id,
                        invoice_id=f'SYN-INV-{invoice_no}',
                        amount_paise=amount,
                    )
                    emit(
                        'financial_transactions',
                        f'SYN-TX-{payment_no}',
                        paid,
                        **refs,
                        contract_id=f'SYN-CTR-{i}',
                        invoice_id=f'SYN-INV-{invoice_no}',
                        payment_id=payment_id,
                        amount_paise=amount,
                        hour=2 if payment_no in anomalies else rng.randrange(9, 18),
                        transaction_type='final_expenditure',
                        financial_year=(
                            f'{paid.year if paid.month >= 4 else paid.year - 1}-'
                            f'{(paid.year + 1 if paid.month >= 4 else paid.year) % 100:02d}'
                        ),
                    )
                    if payment_no in anomalies:
                        emit(
                            'anomaly_ground_truth',
                            f'SYN-TRUTH-{payment_no}',
                            paid,
                            transaction_id=f'SYN-TX-{payment_no}',
                            scenario='unusual_processing_hour',
                            expected_indicator='hour outside simulated office hours',
                            validation_exceptions=[],
                        )
                    payment_no += 1
                invoice_no += 1
        manifest = {
            'schema_version': 2,
            'synthetic': True,
            'seed': seed,
            'cutoff': cutoff.isoformat(),
            'start': start.isoformat(),
            'config': cfg,
            'collections': {
                name: {'count': counts[name], 'sha256': hashes[name].hexdigest()} for name in COLLECTIONS
            },
            'generation_seconds': round(time.perf_counter() - started, 3),
            'status': 'generated',
        }
        (output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        return manifest
    finally:
        for handle in handles.values():
            handle.close()
