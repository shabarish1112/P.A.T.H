"""Reproducible fictional payment records and separate evaluation labels for P.A.T.H."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

SECTORS = ['Education', 'Health', 'Public Works', 'Water Resources', 'Rural Development']
DISTRICTS = ['Bengaluru Urban', 'Mysuru', 'Kalaburagi', 'Tumakuru', 'Dharwad']
START = date(2024, 4, 1)
END = date(2026, 3, 31)
PAYMENT_FIELDS = [
    'transaction_id',
    'date',
    'agency',
    'scheme',
    'vendor',
    'district',
    'amount',
    'sanctioned_amount',
    'payment_type',
    'reversal_flag',
    'cancelled_flag',
    'injected_anomaly',
    'vendor_id',
    'agency_id',
    'invoice_id',
    'contract_id',
    'approval_id',
    'invoice_amount',
    'approved_amount',
    'payment_status',
    'cancelled_on',
]


def financial_year(value: date) -> str:
    year = value.year if value.month >= 4 else value.year - 1
    return f'{year}-{str(year + 1)[-2:]}'


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fields or list(rows[0]), extrasaction='ignore', lineterminator='\n'
        )
        writer.writeheader()
        writer.writerows(rows)


def generate_pack(
    output: Path, transactions: int = 50000, vendors: int = 10000, agencies: int = 10000, seed: int = 20261110
) -> dict[str, Any]:
    if min(vendors, agencies) < len(SECTORS):
        raise ValueError('At least five vendors and five agencies are needed for the five sectors.')
    if transactions < max(vendors, agencies) * 3:
        raise ValueError('Use at least three transactions per entity to retain repeated-payment history.')
    if output.exists() or output.with_suffix('.zip').exists():
        raise FileExistsError('Choose a new output folder; existing datasets are never overwritten.')
    rng = np.random.default_rng(seed)

    def identifier(prefix: str) -> str:
        return f'SYN-{prefix}-{int(rng.integers(0, 2**62)):016X}'

    vendor_rows = []
    agency_rows = []
    vendor_pools: dict[int, list[int]] = defaultdict(list)
    agency_pools: dict[int, list[int]] = defaultdict(list)
    vendor_scale: dict[int, int] = {}
    budgets: dict[tuple[int, int, str], int] = {}
    for index in range(vendors):
        sector = index % len(SECTORS)
        vendor_pools[sector].append(index)
        vendor_scale[index] = int(rng.integers(60000, 650001))
        vendor_rows.append(
            {
                'vendor_id': f'SYN-VN-{index + 1:05d}',
                'vendor_name': f'Synthetic Vendor {index + 1:05d}',
                'sector': SECTORS[sector],
                'home_district': DISTRICTS[int(rng.integers(len(DISTRICTS)))],
                'registered_on': (date(2020, 1, 1) + timedelta(days=int(rng.integers(1000)))).isoformat(),
                'synthetic_bank_reference': f'SYN-BANK-{index + 1:05d}',
                'synthetic_tax_reference': f'SYN-TAX-{index + 1:05d}',
                'is_synthetic': 'true',
            }
        )
    for index in range(agencies):
        sector = index % len(SECTORS)
        agency_pools[sector].append(index)
        for programme in (0, 1):
            for fy in ('2024-25', '2025-26'):
                budgets[index, programme, fy] = int(rng.integers(8000, 30001)) * 10000
        agency_rows.append(
            {
                'agency_id': f'SYN-AG-{index + 1:05d}',
                'agency_name': f'Synthetic {SECTORS[sector]} Unit {index + 1:05d}',
                'sector': SECTORS[sector],
                'district': DISTRICTS[int(rng.integers(len(DISTRICTS)))],
                'agency_type': 'Fictional spending unit',
                'established_on': (date(2015, 1, 1) + timedelta(days=int(rng.integers(1800)))).isoformat(),
                'annual_sanction_2024_25': sum(budgets[index, p, '2024-25'] for p in (0, 1)),
                'annual_sanction_2025_26': sum(budgets[index, p, '2025-26'] for p in (0, 1)),
                'is_synthetic': 'true',
            }
        )
    for pool in [*vendor_pools.values(), *agency_pools.values()]:
        rng.shuffle(pool)
    core_vendors = {key: pool[: max(1, len(pool) // 10)] for key, pool in vendor_pools.items()}
    core_agencies = {key: pool[: max(1, len(pool) // 10)] for key, pool in agency_pools.items()}
    rows: list[dict[str, Any]] = []

    def parties() -> tuple[int, int]:
        sector = int(rng.integers(len(SECTORS)))
        vp = core_vendors[sector] if rng.random() < 0.8 else vendor_pools[sector]
        ap = core_agencies[sector] if rng.random() < 0.8 else agency_pools[sector]
        return int(rng.choice(vp)), int(rng.choice(ap))

    def payment(
        vendor: int,
        agency: int,
        when: date | None = None,
        scenario: str = 'ordinary',
        simulated_fraud: bool = False,
    ) -> dict[str, Any]:
        amount = max(5000, min(1500000, int(rng.lognormal(np.log(vendor_scale[vendor]), 0.35))))
        day = when or START + timedelta(days=int(rng.integers((END - START).days + 1)))
        programme = int(rng.integers(2))
        item = {
            '_uid': len(rows),
            '_vendor': vendor,
            '_agency': agency,
            '_programme': programme,
            '_scenario': scenario,
            '_fraud': simulated_fraud,
            '_original': None,
            '_group': '',
            'date': day.isoformat(),
            'agency': agency_rows[agency]['agency_name'],
            'scheme': f'Synthetic Programme {"AB"[programme]} {agency_rows[agency]["agency_id"]}',
            'vendor': vendor_rows[vendor]['vendor_name'],
            'district': agency_rows[agency]['district'],
            'amount': amount,
            'payment_type': 'Electronic',
            'reversal_flag': 'false',
            'cancelled_flag': 'false',
            'injected_anomaly': str(scenario != 'ordinary').lower(),
            'vendor_id': vendor_rows[vendor]['vendor_id'],
            'agency_id': agency_rows[agency]['agency_id'],
            'invoice_id': identifier('INV'),
            'contract_id': identifier('CON'),
            'approval_id': identifier('APR'),
            'invoice_amount': amount,
            'approved_amount': amount,
            'payment_status': 'Paid',
            'cancelled_on': '',
        }
        rows.append(item)
        return item

    # Cover every entity twice, independently of labels; then add a realistic long tail of activity.
    for sector in range(len(SECTORS)):
        vp, ap = vendor_pools[sector], agency_pools[sector]
        for index in range(2 * max(len(vp), len(ap))):
            payment(vp[index % len(vp)], ap[index % len(ap)])
    counts = {
        'amount_inflation': max(1, transactions // 100),
        'duplicate_invoice': max(1, transactions // 125),
        'paid_after_cancellation': max(1, transactions // 200),
        'split_groups': max(1, transactions // 500),
        'approved_large_payment': max(1, transactions // 125),
        'legitimate_batch_groups': max(1, transactions // 1000),
        'legitimate_zero_reversal': max(1, transactions // 1000),
    }
    special_count = sum(value * (4 if key.endswith('_groups') else 1) for key, value in counts.items())
    if len(rows) + special_count > transactions:
        raise ValueError('Requested transaction count cannot fit entity coverage and scenario groups.')
    while len(rows) < transactions - special_count:
        payment(*parties())
    base = rows.copy()
    for _ in range(counts['amount_inflation']):
        item = payment(*parties(), scenario='amount_inflation', simulated_fraud=True)
        item['amount'] *= int(rng.integers(5, 13))
    for source_index in rng.choice(len(base), size=counts['duplicate_invoice'], replace=False):
        original = base[int(source_index)]
        when = min(END, date.fromisoformat(original['date']) + timedelta(days=int(rng.integers(1, 4))))
        item = payment(original['_vendor'], original['_agency'], when, 'duplicate_invoice', True)
        for key in (
            'amount',
            'scheme',
            '_programme',
            'invoice_id',
            'contract_id',
            'approval_id',
            'invoice_amount',
            'approved_amount',
        ):
            item[key] = original[key]
        item['_original'] = original['_uid']
    for _ in range(counts['paid_after_cancellation']):
        item = payment(*parties(), scenario='paid_after_cancellation', simulated_fraud=True)
        item['cancelled_flag'] = 'true'
        item['cancelled_on'] = (date.fromisoformat(item['date']) - timedelta(days=3)).isoformat()
    for _ in range(counts['approved_large_payment']):
        item = payment(*parties(), scenario='approved_large_payment')
        item['amount'] *= int(rng.integers(6, 15))
        item['invoice_amount'] = item['approved_amount'] = item['amount']
    for scenario, groups, fraud in (
        ('split_payments', counts['split_groups'], True),
        ('legitimate_batch', counts['legitimate_batch_groups'], False),
    ):
        for _ in range(groups):
            vendor, agency = parties()
            anchor = START + timedelta(days=int(rng.integers((END - START).days - 3)))
            contract, approval, group = identifier('CON'), identifier('APR'), identifier('GRP')
            for offset in range(4):
                item = payment(vendor, agency, anchor + timedelta(days=offset), scenario, fraud)
                item['contract_id'], item['approval_id'], item['_group'] = contract, approval, group
                if fraud:
                    item['amount'] = item['invoice_amount'] = int(rng.integers(425000, 495001))
                    item['approved_amount'] = 500000
    for _ in range(counts['legitimate_zero_reversal']):
        item = payment(*parties(), scenario='legitimate_zero_reversal')
        item['amount'] = item['invoice_amount'] = item['approved_amount'] = 0
        item['payment_status'] = 'Reversed'
        item['reversal_flag'] = item['cancelled_flag'] = 'true'
        item['cancelled_on'] = item['date']

    rng.shuffle(rows)
    id_by_uid = {}
    for index, item in enumerate(rows):
        item['transaction_id'] = f'SYN-TX-{index + 1:06d}'
        id_by_uid[item['_uid']] = item['transaction_id']
        fy = financial_year(date.fromisoformat(item['date']))
        item['sanctioned_amount'] = budgets[item['_agency'], item['_programme'], fy]
    rows.sort(key=lambda row: (row['date'], row['transaction_id']))
    labels, splits = [], []
    vendor_counts: Counter[str] = Counter()
    agency_counts: Counter[str] = Counter()
    vendor_fraud: Counter[str] = Counter()
    agency_fraud: Counter[str] = Counter()
    for item in rows:
        vendor_counts[item['vendor_id']] += 1
        agency_counts[item['agency_id']] += 1
        vendor_fraud[item['vendor_id']] += int(item['_fraud'])
        agency_fraud[item['agency_id']] += int(item['_fraud'])
        labels.append(
            {
                'transaction_id': item['transaction_id'],
                'is_simulated_fraud': str(item['_fraud']).lower(),
                'is_injected_anomaly': item['injected_anomaly'],
                'scenario': item['_scenario'],
                'related_transaction_id': id_by_uid.get(item['_original'], ''),
                'scenario_group_id': item['_group'],
                'label_source': 'Fictional generator scenario, not an observed investigation outcome',
            }
        )
        split = (
            'train'
            if item['date'] < '2025-04-01'
            else 'validation'
            if item['date'] < '2025-10-01'
            else 'test'
        )
        splits.append({'transaction_id': item['transaction_id'], 'split': split, 'date': item['date']})
    assert len(rows) == transactions
    assert len(vendor_counts) == vendors and min(vendor_counts.values()) >= 2
    assert len(agency_counts) == agencies and min(agency_counts.values()) >= 2
    assert len({row['transaction_id'] for row in rows}) == transactions
    output.mkdir(parents=True)
    write_csv(output / 'transactions.csv', rows, PAYMENT_FIELDS)
    write_csv(output / 'vendors.csv', vendor_rows)
    write_csv(output / 'agencies.csv', agency_rows)
    write_csv(output / 'transaction_labels.csv', labels)
    write_csv(output / 'temporal_splits.csv', splits)
    for kind, masters, totals, fraud_counts in (
        ('vendor', vendor_rows, vendor_counts, vendor_fraud),
        ('agency', agency_rows, agency_counts, agency_fraud),
    ):
        key = f'{kind}_id'
        write_csv(
            output / f'{kind}_labels.csv',
            [
                {
                    key: row[key],
                    'transaction_count': totals[row[key]],
                    'simulated_fraud_payment_count': fraud_counts[row[key]],
                    'has_simulated_fraud_payment': str(fraud_counts[row[key]] > 0).lower(),
                    'label_source': 'Aggregated fictional transaction scenarios; not entity intent',
                }
                for row in masters
            ],
        )
    manifest = {
        'format_version': 1,
        'seed': seed,
        'is_synthetic': True,
        'currency': 'INR',
        'amount_unit': 'rupees',
        'start_date': START.isoformat(),
        'end_date': END.isoformat(),
        'transactions': transactions,
        'vendors': vendors,
        'agencies': agencies,
        'minimum_payments_per_vendor': min(vendor_counts.values()),
        'minimum_payments_per_agency': min(agency_counts.values()),
        'simulated_fraud_payments': sum(vendor_fraud.values()),
        'scenario_counts': dict(sorted(Counter(row['_scenario'] for row in rows).items())),
        'split_counts': dict(sorted(Counter(row['split'] for row in splits).items())),
        'files': {
            path.name: {'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in sorted(output.glob('*.csv'))
        },
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    (output / 'README.md').write_text(PACK_README, encoding='utf-8')
    with ZipFile(output.with_suffix('.zip'), 'w', ZIP_DEFLATED) as archive:
        for path in sorted(output.iterdir()):
            archive.write(path, f'{output.name}/{path.name}')
    return manifest


PACK_README = """# P.A.T.H. synthetic research data

All organizations, payments, identifiers and outcomes are fictional. These files support development and
simulation evaluation, not real-world fraud-accuracy claims.

## Files and use

- On Datasets, use **Import complete training pack** to upload this ZIP or select all seven CSVs.
  Confirm replacement when needed, then click **Import, train and score**. All files are assigned by name.
  IF, EIF and DIF also start automatically after uploading; follow **Automatic ML analysis** for progress.
- For anomaly screening alone, the separate single-file uploader still accepts **transactions.csv only**.
- **vendors.csv** and **agencies.csv** are linked master tables imported by the complete-pack workflow.
  Every listed entity has at least two transactions. Entity profiles appear from the uploaded
transactions.
- **transaction_labels.csv** contains intentionally simulated case labels, stored separately from
  predictor data.
- **vendor_labels.csv** and **agency_labels.csv** count involvement in those simulated transactions.
  Involvement
  does not establish an organization's intent or make an entire organization a confirmed case.
- **temporal_splits.csv** assigns earlier records to train, then validation and later test periods
  without
  splitting a calendar day across periods. These are assignments, not fitted models or performance
results.
- **manifest.json** contains reproducibility seed, record counts and SHA-256 checksums.

## Scenarios

Ordinary payments coexist with inflated amounts, duplicate invoice payments, payments after cancellation,
and groups of payments below a per-approval limit whose combined value exceeds it. Counterexamples
include
large approved payments, legitimate payment batches and zero-value reversals.

The transaction target `is_simulated_fraud` is an artificial scenario assignment. It is not the same
target
as `injected_anomaly`: deliberately unusual legitimate payments also have injected_anomaly=true.
The latter column is for P.A.T.H.'s existing optional anomaly metrics and is excluded from its model
features.

## Important modeling details

The complete-pack importer validates every join and all entity label totals, trains the supervised
baseline using the supplied temporal split, and persists scores for all payments. Master and label
files are stored with that dataset. Profiles summarize scored payments; they do not independently
predict a vendor's or agency's guilt. Single CSV uploads retain the separate IF/EIF/DIF workflow.

Supervised context uses strictly earlier dates and preprocessing fits train only. Validation selects
the review threshold; test labels are held out. Targets, scenario names, generated IDs and anomaly
labels are excluded from predictors. Cancellation outcomes are excluded because their availability
at payment time is not established, so those cases may be missed. Scores are uncalibrated synthetic
pattern estimates, not real-world fraud probabilities. Shared entities can occur across periods;
unseen-entity generalization needs an additional grouped evaluation.

Agencies here are fictional spending units rather than a claim that 10,000 real departments exist.
Each has
two separately named programmes with independent fiscal-year sanctions. Names and IDs are consistent
within
this pack. Bank and tax references start with SYN and are deliberately not valid real account/tax
identifiers.
Transaction IDs are assigned after shuffling so scenario blocks do not occupy a predictable ID range.
The long tail includes sparse histories. Labels identify injected scenarios, not every possible
statistical outlier.

The default 50,000-row transaction file fits the project's default ML row limit. Upload it manually
to avoid
silently replacing an existing active dataset. Review held-out metrics after complete-pack training,
and follow automatic IF/EIF/DIF progress on Datasets. See docs/SUPERVISED_CLASSIFIER.md in the project.

Reproduce from the backend folder using:
` .\\.venv\\Scripts\\python.exe scripts/generate_synthetic_pack.py --output ../data/new_synthetic_pack`
The generator refuses to overwrite existing folders or ZIP archives.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--output', type=Path, default=Path(__file__).resolve().parents[2] / 'data' / 'synthetic_10000'
    )
    parser.add_argument('--transactions', type=int, default=50000)
    parser.add_argument('--vendors', type=int, default=10000)
    parser.add_argument('--agencies', type=int, default=10000)
    parser.add_argument('--seed', type=int, default=20261110)
    args = parser.parse_args()
    result = generate_pack(args.output, args.transactions, args.vendors, args.agencies, args.seed)
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    'transactions',
                    'vendors',
                    'agencies',
                    'simulated_fraud_payments',
                    'scenario_counts',
                    'split_counts',
                )
            },
            indent=2,
        )
    )
    print(f'Files: {args.output.resolve()}')
    print(f'ZIP: {args.output.with_suffix(".zip").resolve()}')


if __name__ == '__main__':
    main()
