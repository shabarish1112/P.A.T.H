"""Shared historical query scope with explicit validity and knowledge dates."""

from datetime import date

from fastapi import HTTPException


def historical_scope(
    as_of: date | None = None,
    known_as_of: date | None = None,
    financial_year: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, 'date_from must precede date_to')
    clauses = []
    if as_of:
        day = as_of.isoformat()
        clauses.extend(
            [
                {'effective_from': {'$lte': day}},
                {'$or': [{'effective_to': None}, {'effective_to': {'$gt': day}}]},
            ]
        )
    if known_as_of:
        # Legacy rows have no knowledge timestamp and cannot establish historical availability.
        clauses.append({'recorded_at': {'$lte': known_as_of.isoformat()}})
    bounds = {}
    if financial_year:
        bounds = {
            '$gte': date(financial_year, 4, 1).isoformat(),
            '$lt': date(financial_year + 1, 4, 1).isoformat(),
        }
    if date_from:
        bounds['$gte'] = max(bounds.get('$gte', ''), date_from.isoformat())
    if date_to:
        bounds['$lte'] = date_to.isoformat()
    if bounds:
        clauses.append({'effective_from': bounds})
    return {'$and': clauses} if clauses else {}
