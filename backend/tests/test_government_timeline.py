from datetime import date

import mongomock

from app.government.timeline import lifecycle


def test_lifecycle_cursor_keeps_same_day_events_and_excludes_future_records():
    db = mongomock.MongoClient().timeline
    db.ecosystem_contractor_events.insert_one(
        {
            'dataset_id': 'D',
            'id': 'E1',
            'contractor_id': 'C',
            'effective_from': '2011-04-01',
            'recorded_at': '2011-04-01',
            'event': 'established',
        }
    )
    db.ecosystem_payments.insert_many(
        [
            {
                'dataset_id': 'D',
                'id': 'P1',
                'contractor_id': 'C',
                'effective_from': '2011-04-01',
                'recorded_at': '2011-04-01',
                'amount_paise': 100,
            },
            {
                'dataset_id': 'D',
                'id': 'P2',
                'contractor_id': 'C',
                'effective_from': '2026-01-01',
                'recorded_at': '2026-01-01',
                'amount_paise': 200,
            },
        ]
    )
    first = lifecycle(db, 'D', 'contractor_id', 'C', 1, '', date(2018, 3, 31))
    second = lifecycle(db, 'D', 'contractor_id', 'C', 1, first['next_cursor'], date(2018, 3, 31))
    assert first['items'][0]['source_id'] == 'E1'
    assert second['items'][0]['source_id'] == 'P1'
    assert second['next_cursor'] is None
