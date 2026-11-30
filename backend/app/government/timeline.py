"""Bounded lifecycle timeline assembled from persisted source events."""

from datetime import date
from typing import Any

from fastapi import HTTPException
from pymongo.database import Database

from app.government.history import historical_scope

SOURCES = {
    'events': 'contractor_events',
    'lifecycle': 'lifecycle_records',
    'financials': 'contractor_financials',
    'credentials': 'contractor_credentials',
    'bids': 'tender_bids',
    'contracts': 'contracts',
    'invoices': 'invoices',
    'payments': 'payments',
    'inspections': 'project_inspections',
}


def lifecycle(
    db: Database[Any],
    dataset_id: str,
    field: str,
    identity: str,
    limit: int,
    after: str,
    as_of: date | None = None,
    known_as_of: date | None = None,
    financial_year: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict[str, Any]:
    if field not in ('contractor_id', 'project_id', 'agency_id'):
        raise HTTPException(422, 'Unsupported lifecycle scope')
    cursor = None
    if after:
        parts = after.split('|')
        if len(parts) != 3 or parts[1] not in SOURCES:
            raise HTTPException(422, 'Invalid timeline cursor')
        try:
            date.fromisoformat(parts[0])
        except ValueError as error:
            raise HTTPException(422, 'Invalid timeline date') from error
        cursor = tuple(parts)
    items = []
    for kind, collection in SOURCES.items():
        query = {'dataset_id': dataset_id, field: identity} | historical_scope(
            as_of, known_as_of, financial_year, date_from, date_to
        )
        if kind == 'lifecycle':
            from app.government.workflows import visible_scope

            query.update(visible_scope(db, dataset_id))
            query['record_type'] = 'event'
        if cursor:
            day, cursor_kind, cursor_id = cursor
            same: dict[str, Any] = {'effective_from': day}
            if kind == cursor_kind:
                same['id'] = {'$gt': cursor_id}
            if kind < cursor_kind:
                query.setdefault('$and', []).append({'effective_from': {'$gt': day}})
            else:
                query.setdefault('$and', []).append({'$or': [{'effective_from': {'$gt': day}}, same]})
        for row in (
            db[f'ecosystem_{collection}']
            .find(query, {'_id': 0})
            .sort([('effective_from', 1), ('id', 1)])
            .limit(limit + 1)
        ):
            items.append(
                {
                    'id': f'{kind}:{row["id"]}',
                    'source_id': row['id'],
                    'source_kind': 'timeline' if kind == 'events' else kind,
                    'effective_from': row['effective_from'],
                    'event': row.get('payload', {}).get('title', row.get('event', kind)),
                    'description': row.get('payload', {}).get('description'),
                    'previous_state': row.get('payload', {}).get('previous_state'),
                    'new_state': row.get('payload', {}).get('new_state'),
                    'verification_status': row.get('verification_status'),
                    'amount_paise': row.get('amount_paise'),
                    'contractor_id': row.get('contractor_id'),
                    '_cursor': (row['effective_from'], kind, row['id']),
                }
            )
    items.sort(key=lambda row: row['_cursor'])
    next_cursor = '|'.join(items[limit - 1]['_cursor']) if len(items) > limit else None
    for row in items:
        row.pop('_cursor')
    return {'items': items[:limit], 'next_cursor': next_cursor}
