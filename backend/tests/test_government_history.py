from datetime import date

import mongomock
import pytest
from fastapi import HTTPException

from app.government.history import historical_scope


def test_effective_and_known_history_excludes_future_information():
    db = mongomock.MongoClient().history
    db.versions.insert_many(
        [
            {
                'id': 'old',
                'effective_from': '2011-04-01',
                'effective_to': '2018-01-01',
                'recorded_at': '2011-04-02',
            },
            {'id': 'new', 'effective_from': '2018-01-01', 'effective_to': None, 'recorded_at': '2018-01-03'},
            {'id': 'late', 'effective_from': '2017-01-01', 'recorded_at': '2020-01-01'},
            {'id': 'unknown', 'effective_from': '2011-01-01'},
        ]
    )
    scope = historical_scope(date(2017, 3, 31), date(2017, 3, 31))
    assert [row['id'] for row in db.versions.find(scope)] == ['old']
    scope = historical_scope(date(2018, 1, 1), date(2018, 1, 4))
    assert [row['id'] for row in db.versions.find(scope)] == ['new']
    with pytest.raises(HTTPException):
        historical_scope(date_from=date(2020, 1, 1), date_to=date(2019, 1, 1))
