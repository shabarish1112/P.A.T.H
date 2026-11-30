"""Privileged, additive index preparation for the existing national dataset."""

import uuid
from typing import Any

from pymongo.database import Database


def prepare(database: Database[Any]) -> None:
    for collection, field in (
        ('payments', 'id'),
        ('projects', 'id'),
        ('payment_allocations', 'invoice_id'),
        ('payment_allocations', 'payment_id'),
    ):
        database['ecosystem_' + collection].create_index([(field, 1), ('dataset_id', 1)])
    for collection in (
        'financial_transactions',
        'invoices',
        'contracts',
        'budget_allocations',
        'fund_releases',
        'measurement_entries',
    ):
        for field in (
            'effective_from',
            'project_id',
            'contractor_id',
            'agency_id',
            'department_id',
            'state_id',
        ):
            database['ecosystem_' + collection].create_index([('dataset_id', 1), (field, 1)])


def materialize(database: Database[Any], force: bool = False) -> dict[str, Any]:
    """Publish an indexed derivative cash projection; never create new source payments."""
    from app.government.finance import FinancialIntelligence
    from app.schemas.intelligence import FinancialFilters

    service = FinancialIntelligence(database, FinancialFilters())
    if service.materialization and not force:
        return {key: value for key, value in service.materialization.items() if key != '_id'}
    service.materialization = None
    build_id = uuid.uuid4().hex
    database.intelligence_cash.create_index([('dataset_id', 1), ('_build_id', 1), ('id', 1)], unique=True)
    for field in ('effective_from', 'project_id', 'agency_id', 'department_id', 'contractor_id', 'state_id'):
        database.intelligence_cash.create_index([('dataset_id', 1), ('_build_id', 1), (field, 1)])
    pipeline = service.cash_pipeline() + [
        {
            '$lookup': {
                'from': 'ecosystem_projects',
                'localField': 'project_id',
                'foreignField': 'id',
                'as': '_projects',
            }
        },
        {
            '$set': {
                '_project': {
                    '$arrayElemAt': [
                        {
                            '$filter': {
                                'input': '$_projects',
                                'as': 'p',
                                'cond': {'$eq': ['$$p.dataset_id', service.dataset_id]},
                            }
                        },
                        0,
                    ]
                },
                '_payment': {'$arrayElemAt': ['$_payments', 0]},
            }
        },
        {
            '$set': {
                '_build_id': build_id,
                'sector': '$_project.sector',
                'scheme_id': '$_project.scheme_id',
                'rural_urban': '$_project.rural_urban',
                '_payment_status': '$_payment.status',
                '_payment_recorded_at': '$_payment.recorded_at',
                '_payment_effective_from': '$_payment.effective_from',
            }
        },
        {'$project': {'_id': 0, '_payment': 0, '_payments': 0, '_project': 0, '_projects': 0}},
        {
            '$merge': {
                'into': 'intelligence_cash',
                'on': ['dataset_id', '_build_id', 'id'],
                'whenMatched': 'fail',
                'whenNotMatched': 'insert',
            }
        },
    ]
    list(database.ecosystem_financial_transactions.aggregate(pipeline, allowDiskUse=True))
    query = {'dataset_id': service.dataset_id, '_build_id': build_id}
    count = database.intelligence_cash.count_documents(query)
    summary = {'$group': {'_id': None, 'rows': {'$sum': 1}, 'net_paise': {'$sum': '$_net_paise'}}}
    expected = list(database.ecosystem_financial_transactions.aggregate(service.cash_pipeline() + [summary]))
    observed = list(database.intelligence_cash.aggregate([{'$match': query}, summary]))
    if expected != observed:
        raise ValueError('Derived cash count or amount does not reconcile with source records')
    result = {
        'dataset_id': service.dataset_id,
        'build_id': build_id,
        'status': 'ready',
        'derived_eligible_rows': count,
        'version': 'finance-v1',
        'invoice_ready': False,
        'source_reconciliation': expected,
    }
    database.intelligence_read_models.update_one(
        {'dataset_id': service.dataset_id}, {'$set': result}, upsert=True
    )
    return result


def materialize_invoices(database: Database[Any]) -> dict[str, Any]:
    from app.government.active import selected_dataset

    dataset_id = selected_dataset(database)
    metadata = database.intelligence_read_models.find_one({'dataset_id': dataset_id, 'status': 'ready'})
    if not metadata:
        raise ValueError('Build the cash projection first')
    if metadata.get('invoice_ready'):
        return {key: value for key, value in metadata.items() if key != '_id'}
    build_id = metadata['build_id']
    database.intelligence_invoices.create_index([('dataset_id', 1), ('_build_id', 1), ('id', 1)], unique=True)
    for field in ('effective_from', 'project_id', 'contractor_id', 'agency_id', 'state_id'):
        database.intelligence_invoices.create_index([('dataset_id', 1), ('_build_id', 1), (field, 1)])
    pipeline = [
        {'$match': {'dataset_id': dataset_id}},
        {
            '$lookup': {
                'from': 'ecosystem_payment_allocations',
                'localField': 'id',
                'foreignField': 'invoice_id',
                'as': '_a',
            }
        },
        {
            '$set': {
                '_a': {
                    '$filter': {'input': '$_a', 'as': 'a', 'cond': {'$eq': ['$$a.dataset_id', dataset_id]}}
                }
            }
        },
        {
            '$lookup': {
                'from': 'ecosystem_payments',
                'localField': '_a.payment_id',
                'foreignField': 'id',
                'as': '_p',
            }
        },
        {
            '$set': {
                '_allocations': {
                    '$map': {
                        'input': '$_a',
                        'as': 'a',
                        'in': {
                            '$let': {
                                'vars': {
                                    'payment': {
                                        '$arrayElemAt': [
                                            {
                                                '$filter': {
                                                    'input': '$_p',
                                                    'as': 'p',
                                                    'cond': {
                                                        '$and': [
                                                            {'$eq': ['$$p.dataset_id', dataset_id]},
                                                            {'$eq': ['$$p.id', '$$a.payment_id']},
                                                        ]
                                                    },
                                                }
                                            },
                                            0,
                                        ]
                                    }
                                },
                                'in': {
                                    'dataset_id': '$$a.dataset_id',
                                    'id': '$$a.id',
                                    'amount_paise': '$$a.amount_paise',
                                    'effective_from': '$$a.effective_from',
                                    'recorded_at': '$$a.recorded_at',
                                    'payment_id': '$$a.payment_id',
                                    'payment_status': '$$payment.status',
                                    'payment_effective_from': '$$payment.effective_from',
                                    'payment_recorded_at': '$$payment.recorded_at',
                                },
                            }
                        },
                    }
                },
                '_build_id': build_id,
            }
        },
        {'$project': {'_id': 0, '_a': 0, '_p': 0}},
        {
            '$merge': {
                'into': 'intelligence_invoices',
                'on': ['dataset_id', '_build_id', 'id'],
                'whenMatched': 'replace',
                'whenNotMatched': 'insert',
            }
        },
    ]
    list(database.ecosystem_invoices.aggregate(pipeline, allowDiskUse=True))
    count = database.intelligence_invoices.count_documents({'dataset_id': dataset_id, '_build_id': build_id})
    if count != database.ecosystem_invoices.count_documents({'dataset_id': dataset_id}):
        raise ValueError('Invoice projection count does not reconcile')
    database.intelligence_read_models.update_one(
        {'dataset_id': dataset_id, 'build_id': build_id},
        {'$set': {'invoice_ready': True, 'derived_invoice_rows': count}},
    )
    return {'dataset_id': dataset_id, 'invoice_ready': True, 'derived_invoice_rows': count}


if __name__ == '__main__':
    import argparse

    from app.db.mongo import get_db

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--rebuild', action='store_true', help='Publish a new generation after source corrections'
    )
    args = parser.parse_args()
    prepare(get_db())
    print(materialize(get_db(), force=args.rebuild))
    print(materialize_invoices(get_db()))
