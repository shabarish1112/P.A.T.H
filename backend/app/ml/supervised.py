"""Offline supervised baseline. Never mixes synthetic targets with anomaly scores."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict, deque
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler

FEATURES = [
    'amount_log',
    'invoice_ratio',
    'approval_ratio',
    'prior_vendor_ratio',
    'prior_agency_ratio',
    'prior_vendor_payments_30d',
    'prior_invoice_seen',
    'prior_vendor_history_available',
    'prior_agency_history_available',
    'paid_after_recorded_cancellation',
]
REQUIRED = {
    'transaction_id',
    'date',
    'vendor',
    'agency',
    'amount',
    'invoice_amount',
    'approved_amount',
    'invoice_id',
}
NOTICE = (
    'Synthetic-data baseline: scores estimate simulated training patterns, not verified fraud. '
    'Review supporting evidence before taking action.'
)
LABEL_SOURCE = 'Fictional generator scenario, not an observed investigation outcome'


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding='utf-8-sig', newline='') as handle:
        rows = list(csv.DictReader(handle))
    if not rows or len(rows) > 100_000:
        raise ValueError('CSV must contain 1 to 100,000 records')
    return rows


def unique_index(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    result = {row['transaction_id']: row for row in rows}
    if len(result) != len(rows) or '' in result:
        raise ValueError('Transaction IDs must be nonempty and unique')
    return result


def features(rows: list[dict[str, str]]) -> np.ndarray:
    """Use only strictly earlier dates; same-day ordering cannot leak context."""
    if not rows or not REQUIRED.issubset(rows[0]):
        raise ValueError(f'Required columns: {", ".join(sorted(REQUIRED))}')
    unique_index(rows)
    dates = [date.fromisoformat(row['date'][:10]) for row in rows]
    cancellations = [
        date.fromisoformat(value) if (value := row.get('cancelled_on', '').strip()) else None for row in rows
    ]
    amounts = np.array(
        [[float(row[key]) for key in ('amount', 'invoice_amount', 'approved_amount')] for row in rows]
    )
    if not np.isfinite(amounts).all() or (amounts < 0).any():
        raise ValueError('Amounts must be finite and nonnegative, in rupees')
    if any(not row['vendor'].strip() or not row['agency'].strip() for row in rows):
        raise ValueError('Vendor and agency names are required')
    vendors: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    agencies: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    windows: dict[str, deque[date]] = defaultdict(deque)
    invoices: set[tuple[str, str]] = set()
    matrix = np.zeros((len(rows), len(FEATURES)))
    order = sorted(range(len(rows)), key=lambda i: dates[i])
    start = 0
    while start < len(order):
        end = start + 1
        day = dates[order[start]]
        while end < len(order) and dates[order[end]] == day:
            end += 1
        for i in order[start:end]:
            row = rows[i]
            amount, invoice, approval = amounts[i]
            vendor, agency = row['vendor'], row['agency']
            vs, vc = vendors[vendor]
            ags, ac = agencies[agency]
            window = windows[vendor]
            while window and window[0] < day - timedelta(days=30):
                window.popleft()
            matrix[i] = [
                np.log1p(amount),
                min(amount / max(invoice, 1), 100),
                min(amount / max(approval, 1), 100),
                min(amount / max(vs / vc, 1), 100) if vc else 1,
                min(amount / max(ags / ac, 1), 100) if ac else 1,
                len(window),
                bool(row['invoice_id'] and (vendor, row['invoice_id']) in invoices),
                bool(vc),
                bool(ac),
                bool(amount > 0 and (cancelled := cancellations[i]) is not None and cancelled < day),
            ]
        for i in order[start:end]:
            row = rows[i]
            for store, key in ((vendors, row['vendor']), (agencies, row['agency'])):
                store[key][0] += amounts[i, 0]
                store[key][1] += 1
            windows[row['vendor']].append(day)
            if row['invoice_id']:
                invoices.add((row['vendor'], row['invoice_id']))
        start = end
    return matrix


def probabilities(matrix: np.ndarray, artifact: dict[str, Any]) -> np.ndarray:
    version = artifact.get('version')
    names = FEATURES[:-1] if version == 1 else FEATURES
    if version not in (1, 2) or artifact.get('features') != names:
        raise ValueError('Unsupported classifier artifact or feature schema')
    mean, scale, weights = [np.asarray(artifact[key], dtype=float) for key in ('mean', 'scale', 'weights')]
    if (
        any(value.shape != (len(names),) or not np.isfinite(value).all() for value in (mean, scale, weights))
        or (scale <= 0).any()
    ):
        raise ValueError('Invalid classifier parameters')
    intercept = float(artifact['intercept'])
    threshold = float(artifact['threshold'])
    if not np.isfinite(intercept) or not 0 < threshold < 1:
        raise ValueError('Invalid classifier intercept or threshold')
    logits = ((matrix[:, : len(names)] - mean) / scale) @ weights + intercept
    return 1 / (1 + np.exp(-np.clip(logits, -500, 500)))


def metrics(y: np.ndarray, scores: np.ndarray, threshold: float) -> dict[str, Any]:
    precision, recall, f1, _ = precision_recall_fscore_support(
        y, scores >= threshold, average='binary', zero_division=0
    )
    tn, fp, fn, tp = confusion_matrix(y, scores >= threshold, labels=[0, 1]).ravel()
    return {
        'records': len(y),
        'positives': int(y.sum()),
        'precision': float(precision),
        'recall': float(recall),
        'f1': float(f1),
        'average_precision': float(average_precision_score(y, scores)),
        'roc_auc': float(roc_auc_score(y, scores)),
        'confusion_matrix': {'tn': int(tn), 'fp': int(fp), 'fn': int(fn), 'tp': int(tp)},
    }


def train(pack: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise ValueError('Output already exists; choose a new model directory')
    rows = read_csv(pack / 'transactions.csv')
    labels = unique_index(read_csv(pack / 'transaction_labels.csv'))
    splits = unique_index(read_csv(pack / 'temporal_splits.csv'))
    ids = unique_index(rows)
    if ids.keys() != labels.keys() or ids.keys() != splits.keys():
        raise ValueError('Labels and temporal splits must match every transaction exactly')
    targets = [labels[row['transaction_id']]['is_simulated_fraud'].lower() for row in rows]
    if not set(targets) <= {'true', 'false', '1', '0'}:
        raise ValueError('Labels must be true/false or 1/0')
    if any(labels[key].get('label_source') != LABEL_SOURCE for key in ids):
        raise ValueError('This baseline requires the documented fictional generator labels')
    y = np.array([int(value in {'true', '1'}) for value in targets])
    assignments = np.array([splits[row['transaction_id']]['split'] for row in rows])
    if not set(assignments) <= {'train', 'validation', 'test'}:
        raise ValueError('Unknown temporal split')
    masks = {name: assignments == name for name in ('train', 'validation', 'test')}
    dates = np.array([row['date'][:10] for row in rows])
    if any(splits[row['transaction_id']]['date'] != row['date'][:10] for row in rows):
        raise ValueError('Split dates must match transaction dates')
    for name, mask in masks.items():
        if mask.sum() < 10 or len(np.unique(y[mask])) != 2:
            raise ValueError(f'{name} needs at least ten records and both label classes')
    if not (
        max(dates[masks['train']]) < min(dates[masks['validation']])
        and max(dates[masks['validation']]) < min(dates[masks['test']])
    ):
        raise ValueError('Splits must be strictly chronological, without overlapping days')
    matrix = features(rows)
    scaler = StandardScaler().fit(matrix[masks['train']])
    classifier = LogisticRegression(class_weight='balanced', max_iter=2000, random_state=42)
    classifier.fit(scaler.transform(matrix[masks['train']]), y[masks['train']])
    validation_scores = classifier.predict_proba(scaler.transform(matrix[masks['validation']]))[:, 1]
    candidates = np.linspace(0.01, 0.99, 99)
    threshold = float(
        max(candidates, key=lambda t: metrics(y[masks['validation']], validation_scores, t)['f1'])
    )
    artifact = {
        'version': 2,
        'kind': 'synthetic_logistic_baseline',
        'features': FEATURES,
        'mean': scaler.mean_.tolist(),
        'scale': scaler.scale_.tolist(),
        'weights': classifier.coef_[0].tolist(),
        'intercept': float(classifier.intercept_[0]),
        'threshold': threshold,
        'notice': NOTICE,
        'history_policy': 'strictly earlier dates',
    }
    scores = probabilities(matrix, artifact)
    report = {
        'notice': NOTICE,
        'threshold_selection': 'maximum validation F1; test excluded',
        'threshold': threshold,
        'splits': {name: metrics(y[mask], scores[mask], threshold) for name, mask in masks.items()},
        'test_scenarios': {
            scenario: {
                'records': int(mask.sum()),
                'review_recommended': int((scores[mask] >= threshold).sum()),
            }
            for scenario in sorted({label['scenario'] for label in labels.values()})
            if (
                mask := masks['test']
                & np.array([labels[row['transaction_id']]['scenario'] == scenario for row in rows])
            ).any()
        },
        'input_sha256': {
            name: hashlib.sha256((pack / name).read_bytes()).hexdigest()
            for name in ('transactions.csv', 'transaction_labels.csv', 'temporal_splits.csv')
        },
        'limitations': [
            'Synthetic outcomes do not establish real-world accuracy.',
            'Shared entities across periods; unseen-entity performance is not established.',
            'Use cancellation dates known before payment. Same-day event order is unknown.',
            'Scores are uncalibrated; labels are not independently verified.',
        ],
    }
    output.mkdir(parents=True)
    for name, value in (('model.json', artifact), ('evaluation.json', report)):
        (output / name).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    with (output / 'test_predictions.csv').open('x', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                'transaction_id',
                'synthetic_pattern_score',
                'review_recommended',
                'synthetic_label',
                'scenario',
            ],
        )
        writer.writeheader()
        for i in np.flatnonzero(masks['test']):
            key = rows[i]['transaction_id']
            writer.writerow(
                {
                    'transaction_id': key,
                    'synthetic_pattern_score': round(float(scores[i]), 6),
                    'review_recommended': bool(scores[i] >= threshold),
                    'synthetic_label': int(y[i]),
                    'scenario': labels[key]['scenario'],
                }
            )
    return report


def predict(model: Path, transactions: Path, output: Path, history: Path | None = None) -> int:
    if output.exists():
        raise ValueError('Prediction output already exists')
    artifact = json.loads(model.read_text(encoding='utf-8'))
    rows = read_csv(transactions)
    prior = read_csv(history) if history else []
    if prior and max(row['date'][:10] for row in prior) >= min(row['date'][:10] for row in rows):
        raise ValueError('History must end strictly before the first payment to score')
    scores = probabilities(features(prior + rows), artifact)[len(prior) :]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=['transaction_id', 'synthetic_pattern_score', 'review_recommended', 'context_source'],
        )
        writer.writeheader()
        for row, score in zip(rows, scores, strict=True):
            writer.writerow(
                {
                    'transaction_id': row['transaction_id'],
                    'synthetic_pattern_score': round(float(score), 6),
                    'review_recommended': bool(score >= artifact['threshold']),
                    'context_source': 'supplied history and earlier input dates'
                    if prior
                    else 'earlier input dates only; cold start for unseen entities',
                }
            )
    return len(rows)
