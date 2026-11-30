"""Evaluation is separate from feature extraction and never chooses thresholds on test data."""

from typing import Any

import numpy as np
from sklearn.metrics import (
    auc,
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    precision_recall_fscore_support,
    roc_auc_score,
    roc_curve,
)


def evaluate(
    labels: list[int] | None,
    scores: np.ndarray,
    threshold: float,
    top_k: int,
    categories: list[str] | None = None,
) -> dict[str, Any]:
    if scores.ndim != 1 or not len(scores) or not np.isfinite(scores).all():
        raise ValueError('Scores must be a nonempty finite vector')
    if not np.isfinite(threshold) or top_k < 1:
        raise ValueError('Threshold must be finite and review capacity positive')
    if labels is not None and (len(labels) != len(scores) or any(label not in (0, 1) for label in labels)):
        raise ValueError('Binary labels must align exactly with scores')
    predicted = scores > threshold
    result: dict[str, Any] = {
        'observations': len(scores),
        'alerts': int(predicted.sum()),
        'alerts_per_thousand': float(predicted.mean() * 1000),
        'threshold': threshold,
        'label_status': 'unavailable' if labels is None else 'synthetic evaluation only',
        'score_quantiles': np.quantile(scores, [0, 0.25, 0.5, 0.75, 0.95, 1]).tolist(),
    }
    if labels is None:
        return result
    truth = np.asarray(labels)
    precision, recall, f1, _ = precision_recall_fscore_support(
        truth, predicted, average='binary', zero_division=0
    )
    tn, fp, fn, tp = confusion_matrix(truth, predicted, labels=[0, 1]).ravel()
    selected = np.argsort(-scores, kind='stable')[: min(top_k, len(scores))]
    positives = int(truth.sum())
    result.update(
        positives=positives,
        prevalence=float(truth.mean()),
        precision=float(precision),
        recall=float(recall),
        f1=float(f1),
        false_positive_rate=float(fp / (fp + tn)) if fp + tn else None,
        false_negative_rate=float(fn / (tp + fn)) if tp + fn else None,
        precision_at_k=float(truth[selected].mean()),
        recall_at_k=float(truth[selected].sum() / positives) if positives else None,
        confusion_matrix=[[int(tn), int(fp)], [int(fn), int(tp)]],
    )
    if 0 < positives < len(truth):
        p, r, _ = precision_recall_curve(truth, scores)
        fpr, tpr, _ = roc_curve(truth, scores)
        result.update(
            average_precision=float(average_precision_score(truth, scores)),
            pr_auc=float(auc(r, p)),
            roc_auc=float(roc_auc_score(truth, scores)),
            pr_curve=[
                [float(r[i]), float(p[i])] for i in np.linspace(0, len(p) - 1, min(100, len(p)), dtype=int)
            ],
            roc_curve=[
                [float(fpr[i]), float(tpr[i])]
                for i in np.linspace(0, len(fpr) - 1, min(100, len(fpr)), dtype=int)
            ],
        )
    else:
        result.update(
            average_precision=None,
            pr_auc=None,
            roc_auc=None,
            metric_limitation='Both label classes are required for meaningful PR/ROC comparison',
        )
    if categories:
        result['category_recall'] = {
            category: {
                'observations': sum(c == category for c in categories),
                'detected': sum(c == category and bool(predicted[i]) for i, c in enumerate(categories)),
            }
            for category in sorted(set(categories))
            if category != 'unlabelled'
        }
    return result


def ensemble(score_sets: list[np.ndarray], weights: list[float] | None = None) -> np.ndarray:
    if not score_sets or len({len(scores) for scores in score_sets}) != 1:
        raise ValueError('Ensemble inputs require identical aligned observations')
    weights = weights or [1.0] * len(score_sets)
    if len(weights) != len(score_sets) or any(weight < 0 for weight in weights) or sum(weights) <= 0:
        raise ValueError('Ensemble weights must be nonnegative and have positive total')
    return np.average(np.stack(score_sets), axis=0, weights=weights)
