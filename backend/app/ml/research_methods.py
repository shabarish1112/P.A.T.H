"""Validation-only selection, explicit uncertainty and fail-closed research gates."""

import math
from typing import Any

import numpy as np

from app.ml.forensic_evaluation import evaluate


def validate_scores(scores: np.ndarray, labels: list[int] | None = None) -> None:
    if scores.ndim != 1 or not len(scores) or not np.isfinite(scores).all():
        raise ValueError('Scores must be a nonempty finite vector')
    if labels is not None and (len(labels) != len(scores) or any(label not in (0, 1) for label in labels)):
        raise ValueError('Binary labels must align exactly with scores')


def wilson(successes: int, trials: int) -> list[float] | None:
    if not trials:
        return None
    z = 1.959963984540054
    p = successes / trials
    denominator = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denominator
    margin = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    return [max(0, centre - margin), min(1, centre + margin)]


def capacity_metrics(
    labels: list[int], scores: np.ndarray, threshold: float, daily_capacity: int
) -> dict[str, Any]:
    validate_scores(scores, labels)
    result = evaluate(labels, scores, threshold, daily_capacity)
    tn, fp = result['confusion_matrix'][0]
    fn, tp = result['confusion_matrix'][1]
    result.update(
        true_positive=tp,
        false_positive=fp,
        true_negative=tn,
        false_negative=fn,
        precision_interval=wilson(tp, tp + fp),
        recall_interval=wilson(tp, tp + fn),
        review_capacity=daily_capacity,
        estimated_review_days=math.ceil((tp + fp) / daily_capacity),
        uncertainty_notice='Wilson marginal intervals do not account for correlated scenario groups',
    )
    for k in (10, 50, 100):
        order = np.argsort(-scores, kind='stable')[: min(k, len(scores))]
        captured = int(np.asarray(labels)[order].sum())
        result[f'precision_at_{k}'] = captured / len(order)
        result[f'recall_at_{k}'] = captured / sum(labels) if sum(labels) else None
    return result


def threshold_options(labels: list[int], scores: np.ndarray, capacity: int = 50) -> list[dict[str, Any]]:
    validate_scores(scores, labels)
    candidates = np.unique(np.concatenate([np.quantile(scores, np.linspace(0, 1, 21)), [-1e-12, 1.0]]))
    return [capacity_metrics(labels, scores, float(value), capacity) for value in candidates]


def select_threshold(
    labels: list[int], scores: np.ndarray, objective: str, capacity: int = 50
) -> dict[str, Any]:
    options = threshold_options(labels, scores, capacity)
    if objective == 'high_recall':
        feasible = [row for row in options if row['alerts_per_thousand'] <= 250]
        fields = ('recall', 'f1')
    elif objective == 'high_precision':
        feasible = [row for row in options if row['alerts'] > 0]
        fields = ('precision', 'recall')
    elif objective == 'capacity':
        feasible = [row for row in options if row['alerts'] <= capacity]
        fields = ('recall', 'precision')
    elif objective == 'balanced':
        feasible = options
        fields = ('f1', 'precision')
    else:
        raise ValueError('Unknown validation threshold objective')

    def ordering(row: dict[str, Any]) -> tuple[float, float, int]:
        return row[fields[0]], row[fields[1]], -row['alerts']

    chosen = max(feasible or options, key=ordering)
    return chosen | {'objective': objective, 'selection_scope': 'validation only'}


def promotion_gate(
    metrics: dict[str, Any],
    categories: int,
    independent_groups: int,
    min_recall: float = 0.7,
    min_precision: float = 0.5,
    min_f1: float = 0.6,
) -> dict[str, Any]:
    checks = {
        'recall': metrics.get('recall', 0) >= min_recall,
        'precision': metrics.get('precision', 0) >= min_precision,
        'f1': metrics.get('f1', 0) >= min_f1,
        'ranking_above_prevalence': (metrics.get('average_precision') or 0)
        > metrics.get('prevalence', 1) * 1.2,
        'heldout_positive_observations': metrics.get('positives', 0) >= 200,
        'multiple_categories': categories >= 2,
        'independent_positive_groups': independent_groups >= 100,
        'false_positive_burden': metrics.get('false_positive_rate', 1) <= 0.05,
    }
    return {
        'passed': all(checks.values()),
        'checks': checks,
        'notice': 'Synthetic research stretch gates only; not real-world fraud or production validation',
    }
