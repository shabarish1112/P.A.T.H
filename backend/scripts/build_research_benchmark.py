"""One-shot staged benchmark construction under an explicit maintenance identity."""

import os
from pathlib import Path

from pymongo import MongoClient

from app.government.research_benchmark import BENCHMARK, construct


def main() -> None:
    with MongoClient(os.environ['PATH_RESEARCH_BUILDER_URI']) as client:
        db = client[os.environ.get('MONGO_DB', 'path_government')]
        dataset = db.settings.find_one({'_id': 'active_dataset_id'})['value']
        existing = db.forensic_research_benchmarks.find_one({'id': BENCHMARK})
        if existing:
            print('Existing locked benchmark preserved: ' + BENCHMARK)
            return
        baseline = 'cb84a287-fcb9-41c7-acda-c9e274204484'
        # The protected baseline lacks recorded_at; use its published, date-enriched national counterpart.
        context_dataset = dataset
        source = list(
            db.ecosystem_financial_transactions.find(
                {
                    'dataset_id': context_dataset,
                    'effective_from': {'$lte': '2016-12-31'},
                    'recorded_at': {'$lte': '2016-12-31'},
                    'amount_paise': {'$gt': 0},
                },
                {
                    '_id': 0,
                    'id': 1,
                    'dataset_id': 1,
                    'contractor_id': 1,
                    'agency_id': 1,
                    'project_id': 1,
                    'amount_paise': 1,
                },
            )
            .sort('id', 1)
            .limit(1000)
        )
        for row in source:
            row['scope_dataset_id'] = dataset
        records, labels, manifest = construct(source)
        manifest['protected_baseline_preserved'] = baseline
        manifest['context_provenance_note'] = (
            'Baseline recorded_at is unavailable. Construction uses the published national '
            'counterpart with known pre-2017 dates; baseline records were not modified.'
        )
        for name in ('forensic_research_records', 'forensic_research_labels'):
            db[name].create_index(
                [('benchmark_id', 1), ('id' if name.endswith('records') else 'entity_id', 1)], unique=True
            )
        db.forensic_research_benchmarks.create_index('id', unique=True)
        db.forensic_research_records.insert_many([dict(row) for row in records])
        db.forensic_research_labels.insert_many([dict(row) for row in labels])
        db.forensic_research_benchmarks.insert_one(dict(manifest))
        import json

        root = Path(__file__).resolve().parents[2]
        (root / '.local/level4-1-benchmark-manifest.json').write_text(
            json.dumps(manifest, indent=2), encoding='utf-8'
        )
        print(
            f'Staged {len(records)} research records and {len(labels)} protected construction labels; '
            'operational data unchanged.'
        )


if __name__ == '__main__':
    main()
