"""Read-only audit; runtime/evaluator URIs are supplied privately through environment."""

import json
import os
from pathlib import Path

from pymongo import MongoClient

from app.government.research_diagnostics import audit


def main() -> None:
    original_path = Path(__file__).resolve().parents[2] / '.local/level4-benchmark-transactions-900.json'
    original = json.loads(original_path.read_text(encoding='utf-8'))
    with (
        MongoClient(os.environ['MONGO_URI']) as runtime,
        MongoClient(os.environ['FORENSIC_EVALUATION_MONGO_URI']) as evaluator,
    ):
        database = os.environ.get('MONGO_DB', 'path_government')
        report = audit(runtime[database], evaluator[database], original)
    target = original_path.with_name('level4-1-zero-recall-audit.json')
    if (
        target.exists()
        and json.loads(target.read_text(encoding='utf-8'))['dataset_id'] != report['dataset_id']
    ):
        raise ValueError('Diagnostic dataset differs; preserve prior report separately')
    target.write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print(
        json.dumps(
            {
                'scenario_records': report['ground_truth']['scenario_records'],
                'sampled_positives': report['survival']['sampled_original_evaluation'],
                'excluded_by_sampling': report['survival']['excluded_by_sampling'],
                'report': str(target),
            }
        )
    )


if __name__ == '__main__':
    main()
