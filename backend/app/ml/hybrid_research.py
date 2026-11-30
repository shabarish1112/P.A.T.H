"""Bounded predeclared confirmation experiment; no tuning of the consumed v1 holdout."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any

import numpy as np

from app.government.research_benchmark import FEATURES, extract
from app.ml.research_methods import capacity_metrics, promotion_gate, select_threshold
from app.services.research_service import grouped_recall_interval, rules

BENCHMARK = 'path-hybrid-confirmation-v2'
VERSION = 'financial-hybrid-research-v2'
NAMES = [*FEATURES, 'payments_3d', 'burst_vs_prior30', 'prior30_daily_rate']


def features(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    base = {row['entity_id']: row for row in extract(records)}
    history: dict[str, list[str]] = defaultdict(list)
    pending: list[dict[str, Any]] = []
    day = ''
    for record in sorted(records, key=lambda r: (r['effective_from'], r['id'])):
        if record['effective_from'] != day:
            for previous in pending:
                history[previous['contractor_id']].append(previous['effective_from'])
            pending.clear()
            day = record['effective_from']
        dates = history[record['contractor_id']]
        current = date.fromisoformat(day)
        recent = sum(value >= (current - timedelta(days=3)).isoformat() for value in dates)
        older = sum(
            (current - timedelta(days=33)).isoformat() <= value < (current - timedelta(days=3)).isoformat()
            for value in dates
        )
        base[record['id']]['values'].update(
            payments_3d=recent, burst_vs_prior30=recent / max(1, older / 10), prior30_daily_rate=older / 30
        )
        base[record['id']]['feature_version'] = VERSION
        pending.append(record)
    return list(base.values())


def channels(rows: list[dict[str, Any]]) -> dict[str, np.ndarray]:
    temporal = np.asarray(
        [min(1, r['values']['burst_vs_prior30'] / 4) if r['values']['payments_3d'] >= 2 else 0 for r in rows]
    )
    contextual = np.asarray(
        [
            max(
                min(1, max(0, (r['values']['vendor_mean_ratio'] or 1) - 1) / 8),
                min(1, max(0, (r['values']['vendor_median_ratio'] or 1) - 1) / 8),
            )
            for r in rows
        ]
    )
    return {'temporal': temporal, 'contextual': contextual, 'rules': rules(rows)}


def evaluate_channel(
    rows: list[dict[str, Any]], labels: list[dict[str, Any]], scores: np.ndarray, threshold: float
) -> dict[str, Any]:
    indexed = {r['entity_id']: r for r in labels}
    truth = [indexed[r['entity_id']]['label'] for r in rows]
    metrics = capacity_metrics(truth, scores, threshold, 50)
    categories = Counter(
        indexed[r['entity_id']]['category'] for r in rows if indexed[r['entity_id']]['label']
    )
    detected = Counter(
        indexed[r['entity_id']]['category']
        for i, r in enumerate(rows)
        if indexed[r['entity_id']]['label'] and scores[i] > threshold
    )
    positive_groups = {r['group_id'] for r in labels if r['label']}
    found_groups = {
        r['group_id']
        for i, r in enumerate(rows)
        if indexed[r['entity_id']]['label'] and scores[i] > threshold
    }
    metrics['category_recall'] = {
        key: {'positive': total, 'detected': detected[key], 'recall': detected[key] / total}
        for key, total in categories.items()
    }
    metrics['scenario_recall'] = len(found_groups) / len(positive_groups) if positive_groups else None
    metrics['group_bootstrap_recall_interval'] = grouped_recall_interval(rows, truth, scores, threshold)
    gate = promotion_gate(metrics, len(categories), len(positive_groups))
    return {'metrics': metrics, 'promotion_gate': gate}


def validation_selection(
    rows: list[dict[str, Any]], labels: list[dict[str, Any]], outputs: dict[str, np.ndarray]
) -> dict[str, Any]:
    index = {r['entity_id']: r['label'] for r in labels}
    truth = [index[r['entity_id']] for r in rows]
    selected = {key: select_threshold(truth, value, 'balanced', 50) for key, value in outputs.items()}
    primary = max(
        selected, key=lambda key: (selected[key]['f1'], selected[key]['average_precision'] or 0, key)
    )
    return {
        'primary': primary,
        'thresholds': {k: v['threshold'] for k, v in selected.items()},
        'validation': selected,
    }
