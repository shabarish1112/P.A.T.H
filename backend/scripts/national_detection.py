"""Run/resume the full deterministic national pass using a least-privilege runtime URI."""

import json
import os
from datetime import date

from pymongo import MongoClient

from app.services.national_detection import execute, start


def main() -> None:
    with MongoClient(os.environ['MONGO_URI']) as client:
        db = client[os.environ.get('MONGO_DB', 'path_government')]
        dataset = db.settings.find_one({'_id': 'active_dataset_id'})['value']
        row = start(db, dataset, date(2026, 11, 26))
        print(json.dumps({'job_id': row['id'], 'status': row['status']}), flush=True)
        execute(db, row['id'])
        result = db.financial_detection_jobs.find_one({'id': row['id']}, {'_id': 0})
        print(json.dumps(result, default=str), flush=True)


if __name__ == '__main__':
    main()
