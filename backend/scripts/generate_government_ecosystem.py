"""Generate an isolated, connected synthetic procurement foundation in integer paise."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path


def generate(count: int, seed: int, cutoff: date) -> dict[str, list[dict]]:
    start = date(2011, 4, 1)
    if count < 1 or cutoff < start + timedelta(days=180):
        raise ValueError('Positive count and at least 180 simulation days required')
    rng = random.Random(seed)  # noqa: S311 -- deterministic synthetic data, no secrets
    records: dict[str, list[dict]] = {
        name: []
        for name in (
            'government_organizations',
            'contractors',
            'contractor_versions',
            'projects',
            'tenders',
            'tender_bids',
            'contracts',
            'invoices',
            'payments',
            'payment_allocations',
            'financial_transactions',
            'contractor_events',
        )
    }

    def add(collection: str, identity: str, day: date, **fields: object) -> None:
        records[collection].append(
            dict(id=identity, synthetic=True, effective_from=day.isoformat(), **fields)
        )

    add(
        'government_organizations',
        'SYN-ORG-KA',
        start,
        name='Synthetic Karnataka Works Authority',
        state='Karnataka',
    )
    for index in range(count):
        key = f'{index + 1:06d}'
        contractor = f'SYN-CON-{key}'
        established = start
        award = established + timedelta(days=rng.randrange(90, (cutoff - start).days - 59))
        paid = award + timedelta(days=60)
        amount = rng.randint(100000, 10000000) * 100
        project, tender, contract, invoice, payment = (
            f'SYN-{prefix}-{key}' for prefix in ('PRJ', 'TND', 'CTR', 'INV', 'PAY')
        )
        add(
            'contractors',
            contractor,
            established,
            name=f'Synthetic Contractor {key}',
            email=f'contractor-{key}@example.com',
        )
        add(
            'contractor_versions',
            f'SYN-VER-{key}',
            established,
            contractor_id=contractor,
            effective_to=None,
            version_number=1,
            recorded_at=established.isoformat(),
            previous_version_id=None,
            change_reason='Synthetic establishment',
            changed_by='synthetic-generator',
        )
        add('contractor_events', f'SYN-EVT-{key}', established, contractor_id=contractor, event='established')
        add(
            'projects',
            project,
            established,
            agency_id='SYN-ORG-KA',
            name=f'Synthetic Works {key}',
            sanctioned_paise=amount,
        )
        add(
            'tenders',
            tender,
            established + timedelta(days=30),
            project_id=project,
            agency_id='SYN-ORG-KA',
            methodology='lowest_qualified_bid',
            status='awarded',
        )
        for rank in (1, 2):
            bidder = contractor if rank == 1 else f'SYN-CON-{(index + 1) % count + 1:06d}'
            add(
                'tender_bids',
                f'SYN-BID-{key}-{rank}',
                award - timedelta(days=15),
                tender_id=tender,
                contractor_id=bidder,
                quoted_paise=amount * rank,
                status='awarded' if rank == 1 else 'unsuccessful',
            )
        add(
            'contracts',
            contract,
            award,
            tender_id=tender,
            project_id=project,
            contractor_id=contractor,
            winning_bid_id=f'SYN-BID-{key}-1',
            approved_paise=amount,
        )
        add(
            'invoices',
            invoice,
            paid - timedelta(days=10),
            contract_id=contract,
            contractor_id=contractor,
            gross_paise=amount,
            deductions_paise=amount // 10,
            net_paise=amount - amount // 10,
        )
        net = amount - amount // 10
        add(
            'payments',
            payment,
            paid,
            contractor_id=contractor,
            contract_id=contract,
            amount_paise=net,
            status='settled',
        )
        add(
            'payment_allocations',
            f'SYN-ALLOC-{key}',
            paid,
            payment_id=payment,
            invoice_id=invoice,
            amount_paise=net,
        )
        add(
            'financial_transactions',
            f'SYN-TX-{key}',
            paid,
            payment_id=payment,
            project_id=project,
            agency_id='SYN-ORG-KA',
            contractor_id=contractor,
            amount_paise=net,
            transaction_type='final_expenditure',
            financial_year=(
                f'{paid.year if paid.month >= 4 else paid.year - 1}-'
                f'{(paid.year + 1 if paid.month >= 4 else paid.year) % 100:02d}'
            ),
        )
    validate(records, cutoff)
    return records


def validate(records: dict[str, list[dict]], cutoff: date) -> None:
    targets = {name: {row['id']: row for row in rows} for name, rows in records.items()}
    links = {
        'contractor_id': 'contractors',
        'agency_id': 'government_organizations',
        'project_id': 'projects',
        'tender_id': 'tenders',
        'contract_id': 'contracts',
        'invoice_id': 'invoices',
        'payment_id': 'payments',
        'winning_bid_id': 'tender_bids',
    }
    for name, rows in records.items():
        if len(targets[name]) != len(rows):
            raise ValueError(f'Duplicate identifier in {name}')
        for row in rows:
            if date.fromisoformat(row['effective_from']) > cutoff:
                raise ValueError('Record exceeds cutoff')
            for field, collection in links.items():
                if field in row:
                    parent = targets[collection].get(row[field])
                    if parent is None or parent['effective_from'] > row['effective_from']:
                        raise ValueError(f'Invalid historical reference {field} in {row["id"]}')
    for row in records['invoices']:
        if row['gross_paise'] - row['deductions_paise'] != row['net_paise']:
            raise ValueError('Invoice fails reconciliation')
    allocated: dict[str, int] = {}
    for row in records['payment_allocations']:
        allocated[row['payment_id']] = allocated.get(row['payment_id'], 0) + row['amount_paise']
    for row in records['payments']:
        if allocated.get(row['id']) != row['amount_paise']:
            raise ValueError('Payment fails reconciliation')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=100)
    parser.add_argument('--seed', type=int, default=20261126)
    parser.add_argument('--cutoff', type=date.fromisoformat, default=date(2026, 11, 26))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument(
        '--config', type=Path, help='Stream a Phase 2 configuration instead of the legacy sample'
    )
    args = parser.parse_args()
    if args.config:
        from app.government.simulation import simulate

        print(
            json.dumps(
                simulate(args.output, json.loads(args.config.read_text()), args.seed, args.cutoff), indent=2
            )
        )
        return
    records = generate(args.count, args.seed, args.cutoff)
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = {'synthetic': True, 'seed': args.seed, 'cutoff': args.cutoff.isoformat(), 'collections': {}}
    for name, rows in records.items():
        payload = ''.join(json.dumps(row, sort_keys=True) + '\n' for row in rows).encode()
        (args.output / f'{name}.jsonl').write_bytes(payload)
        manifest['collections'][name] = {'count': len(rows), 'sha256': hashlib.sha256(payload).hexdigest()}
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
