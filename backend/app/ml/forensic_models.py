"""JSON-only CPU detectors. EIF uses fresh random hyperplanes at each node.

DIF uses independent random nonlinear representation ensembles (the paper's
non-CERE option), isolation partitions and deviation-enhanced path scoring.
Representation normalization is fitted on training data, never inference batches.
"""

import math
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest

from app.schemas.forensics import ResearchRun


def c_factor(size: int) -> float:
    if size <= 1:
        return 0.0
    if size == 2:
        return 1.0
    return 2 * (math.log(size - 1) + float(np.euler_gamma)) - 2 * (size - 1) / size


def fit_preprocessor(matrix: np.ndarray) -> dict[str, Any]:
    if np.isinf(matrix).any():
        raise ValueError('Infinite features are invalid')
    keep = np.flatnonzero(np.any(~np.isnan(matrix), axis=0))
    if not len(keep):
        raise ValueError('No observed training features')
    medians = np.nanmedian(matrix[:, keep], axis=0)
    filled = np.where(np.isnan(matrix[:, keep]), medians, matrix[:, keep])
    lower, upper = np.quantile(filled, [0.25, 0.75], axis=0)
    spread = upper - lower
    # Zero IQR may coexist with rare meaningful nonzero values; retain rather than delete them.
    scale = np.where(spread > 0, spread, np.where(np.std(filled, axis=0) > 0, np.std(filled, axis=0), 1))
    return {
        'keep': keep.tolist(),
        'median': medians.tolist(),
        'scale': scale.tolist(),
        'constant': (np.ptp(filled, axis=0) == 0).tolist(),
        'missing_fraction': np.mean(np.isnan(matrix), axis=0).tolist(),
    }


def transform(matrix: np.ndarray, state: dict[str, Any]) -> np.ndarray:
    if np.isinf(matrix).any():
        raise ValueError('Infinite features are invalid')
    selected = matrix[:, state['keep']]
    filled = np.where(np.isnan(selected), state['median'], selected)
    return (filled - state['median']) / state['scale']


def export_if(model: IsolationForest) -> dict[str, Any]:
    trees = []
    for estimator, columns in zip(model.estimators_, model.estimators_features_, strict=True):
        tree = estimator.tree_
        trees.append(
            {
                'left': tree.children_left.tolist(),
                'right': tree.children_right.tolist(),
                'feature': [int(columns[index]) if index >= 0 else -1 for index in tree.feature],
                'threshold': tree.threshold.tolist(),
                'size': tree.n_node_samples.tolist(),
            }
        )
    return {'trees': trees, 'sample_size': int(model.max_samples_)}


def fit_if(matrix: np.ndarray, config: ResearchRun, seed: int, trees: int | None = None) -> dict[str, Any]:
    model = IsolationForest(
        n_estimators=trees or config.n_estimators,
        max_samples=min(config.max_samples, len(matrix)),
        max_features=config.max_features,
        contamination='auto',
        random_state=seed,
        n_jobs=1,
    ).fit(matrix)
    return export_if(model)


def fit_eif(matrix: np.ndarray, config: ResearchRun) -> dict[str, Any]:
    rng = np.random.default_rng(config.seed)
    dimensions = matrix.shape[1]
    extension = dimensions - 1 if config.extension_level is None else config.extension_level
    if extension >= dimensions:
        raise ValueError('EIF extension must be below the observed feature dimension')
    size = min(config.max_samples, len(matrix))
    limit = math.ceil(math.log2(size))

    def grow(data: np.ndarray, depth: int, nodes: list[dict[str, Any]]) -> int:
        index = len(nodes)
        node: dict[str, Any] = {'size': len(data), 'left': -1, 'right': -1}
        nodes.append(node)
        if depth >= limit or len(data) <= 1 or np.all(np.ptp(data, axis=0) == 0):
            return index
        normal = np.asarray(rng.normal(size=dimensions), dtype=float)
        normal[rng.choice(dimensions, dimensions - extension - 1, replace=False)] = 0
        point = rng.uniform(np.min(data, axis=0), np.max(data, axis=0))
        threshold = float(point @ normal)
        mask = data @ normal < threshold
        node.update(normal=normal.tolist(), threshold=threshold)
        node['left'] = grow(data[mask], depth + 1, nodes)
        node['right'] = grow(data[~mask], depth + 1, nodes)
        return index

    trees = []
    for _ in range(config.n_estimators):
        nodes: list[dict[str, Any]] = []
        grow(matrix[rng.choice(len(matrix), size, replace=False)], 0, nodes)
        trees.append(nodes)
    return {'hyperplane_trees': trees, 'sample_size': size, 'extension_level': extension}


def tree_paths(matrix: np.ndarray, forest: dict[str, Any], enhanced: bool = False) -> np.ndarray:
    paths, deviations = [], []
    for tree in forest.get('hyperplane_trees', forest.get('trees', [])):
        lengths, distance, counts = (np.zeros(len(matrix)) for _ in range(3))
        if enhanced and not isinstance(tree, list) and len(tree['left']) == 1:
            paths.append(lengths)
            deviations.append(distance)
            continue
        stack = [(0, np.arange(len(matrix)), 0)]
        while stack:
            index, rows, depth = stack.pop()
            if not len(rows):
                continue
            node = (
                tree[index] if isinstance(tree, list) else {key: value[index] for key, value in tree.items()}
            )
            if node['left'] == -1:
                lengths[rows] = depth + c_factor(node['size'])
                continue
            projected = matrix[rows] @ node['normal'] if 'normal' in node else matrix[rows, node['feature']]
            mask = projected < node['threshold'] if 'normal' in node else projected <= node['threshold']
            distance[rows] += np.abs(projected - node['threshold'])
            counts[rows] += np.abs(projected - node['threshold']) > 0
            stack.extend([(node['left'], rows[mask], depth + 1), (node['right'], rows[~mask], depth + 1)])
        paths.append(lengths)
        deviations.append(distance / (counts + 1e-6))
    score = 2 ** (-np.mean(paths, axis=0) / max(c_factor(forest['sample_size']), 1e-12))
    return score * np.mean(deviations, axis=0) if enhanced else score


def represent(matrix: np.ndarray, layers: list[dict[str, Any]]) -> np.ndarray:
    output = matrix
    for index, layer in enumerate(layers):
        output = output @ np.asarray(layer['weights'])
        if index < len(layers) - 1:
            output = np.tanh(output)
    return output


def fit_detector(matrix: np.ndarray, algorithm: str, config: ResearchRun) -> dict[str, Any]:
    state: dict[str, Any] = {'algorithm': algorithm, 'preprocessor': fit_preprocessor(matrix)}
    scaled = transform(matrix, state['preprocessor'])
    if algorithm == 'if':
        state.update(fit_if(scaled, config, config.seed))
    elif algorithm == 'eif':
        state.update(fit_eif(scaled, config))
    elif algorithm == 'dif':
        rng = np.random.default_rng(config.seed)
        members = []
        for index in range(config.representations):
            widths = [scaled.shape[1], config.hidden_dim, config.hidden_dim // 2, config.representation_dim]
            layers = [
                {'weights': rng.normal(size=(a, b)).tolist()}
                for a, b in zip(widths[:-1], widths[1:], strict=True)
            ]
            raw = represent(scaled, layers)
            mean, scale = np.mean(raw, axis=0), np.std(raw, axis=0)
            scale[scale == 0] = 1
            encoded = np.tanh((raw - mean) / scale)
            members.append(
                {
                    'layers': layers,
                    'mean': mean.tolist(),
                    'scale': scale.tolist(),
                    'forest': fit_if(
                        encoded,
                        config,
                        config.seed + index,
                        max(2, config.n_estimators // config.representations),
                    ),
                }
            )
        state['members'] = members
    elif algorithm != 'statistical':
        raise ValueError('Unsupported algorithm')
    return state


def score_detector(matrix: np.ndarray, state: dict[str, Any]) -> np.ndarray:
    scaled = transform(matrix, state['preprocessor'])
    if state['algorithm'] == 'statistical':
        return np.max(np.abs(scaled), axis=1)
    if state['algorithm'] == 'dif':
        scores = []
        for member in state['members']:
            encoded = np.tanh((represent(scaled, member['layers']) - member['mean']) / member['scale'])
            scores.append(tree_paths(encoded, member['forest'], enhanced=True))
        return np.mean(scores, axis=0)
    return tree_paths(scaled, state)


def normalize(raw: np.ndarray, reference: list[float]) -> np.ndarray:
    """Frozen validation empirical CDF; a score, not a probability of wrongdoing."""
    if (
        raw.ndim != 1
        or not len(raw)
        or not np.isfinite(raw).all()
        or not reference
        or not np.isfinite(reference).all()
    ):
        raise ValueError('Normalization requires finite scores and a nonempty validation reference')
    if np.any(np.diff(reference) < 0):
        raise ValueError('Validation reference must be sorted')
    return np.searchsorted(np.asarray(reference), raw, side='right') / len(reference)
