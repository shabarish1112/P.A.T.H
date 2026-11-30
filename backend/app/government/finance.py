"""Shared financial definitions and dataset-scoped analytical queries. Money is integer paise."""

from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from pymongo.database import Database

from app.government.active import selected_dataset
from app.government.history import historical_scope
from app.government.workflows import business_today, visible_scope
from app.schemas.intelligence import FinancialFilters

VERSION = 'finance-v1'
SOURCES = {
    'transactions': ('financial_transactions', 'amount_paise'),
    'budgets': ('budget_allocations', 'amount_paise'),
    'releases': ('fund_releases', 'amount_paise'),
    'contracts': ('contracts', 'approved_paise'),
    'measurements': ('measurement_entries', 'certified_paise'),
    'invoices': ('invoices', 'net_paise'),
    'payments': ('payments', 'amount_paise'),
    'projects': ('projects', 'sanctioned_paise'),
    'tenders': ('tenders', None),
    'bids': ('tender_bids', 'quoted_paise'),
    'inspections': ('project_inspections', None),
}
INCOMING = ['refund', 'recovery', 'reversal']
EXTERNAL = ['final_expenditure', 'external_payment', *INCOMING]
METRICS = {
    'gross_disbursements_paise': (
        'Eligible settled external payments before returns',
        'sum positive external payments',
    ),
    'net_disbursements_paise': (
        'External payments less recorded refunds, recoveries and reversals',
        'gross - returns',
    ),
    'refunds_paise': ('Recorded settled refunds', 'sum absolute refund amounts'),
    'recoveries_paise': (
        'Recorded settled recoveries; excludes case allegations',
        'sum absolute recovery amounts',
    ),
    'reversals_paise': ('Recorded settled cash reversals', 'sum absolute reversal amounts'),
    'internal_transfers_paise': (
        'Funding releases; not independent final expenditure',
        'sum internal fund releases',
    ),
    'budget_allocation_paise': (
        'Recorded project allocations in the selected period',
        'sum allocation amount',
    ),
    'awarded_contract_paise': (
        'Recorded approved awards; not recognized revenue',
        'sum approved award amount',
    ),
    'certified_work_paise': (
        'Work certified in the selected period; not cash cost',
        'sum certified measurement amount',
    ),
    'net_payable_paise': ('Net invoice claims recorded in the period', 'sum invoice net payable'),
    'outstanding_certified_paise': (
        'Remaining selected invoice claims after known settled allocations',
        'sum max(invoice net - net eligible allocations, 0)',
    ),
}
METRICS.update(
    {
        'actual_external_cash_paise': (
            'Net external cash movement',
            'gross_disbursements - refunds - recoveries - reversals',
        ),
        'fund_release_paise': (
            'Recorded internal funding releases',
            'sum fund release amounts; not final expenditure',
        ),
        'cash_utilization_ratio': (
            'Cash paid relative to recorded allocations',
            'net external cash / allocation',
        ),
        'certified_expenditure_ratio': (
            'Certified work relative to allocation',
            'certified work / allocation',
        ),
        'award_to_allocation_ratio': (
            'Approved awards relative to allocation',
            'approved award value / allocation; not active commitment utilization',
        ),
        'fund_release_ratio': (
            'Recorded releases relative to allocations',
            'fund release amount / allocation',
        ),
        'cash_budget_variance_paise': ('Cash less comparable allocation', 'net external cash - allocation'),
        'unspent_released_paise': ('Releases less external cash', 'recorded releases - net external cash'),
        'net_profit_margin': ('Reported net profit margin', 'profit / revenue'),
        'gross_profit_margin': ('Gross margin where gross-profit evidence exists', 'gross profit / revenue'),
        'current_ratio': (
            'Current asset coverage of current liabilities',
            'current assets / current liabilities',
        ),
        'debt_to_equity': (
            'Loan debt relative to equity',
            'loans / equity; total liabilities are not substituted for debt',
        ),
        'return_on_average_assets': (
            'Net profit return on average assets',
            'profit / ((opening assets + closing assets) / 2)',
        ),
        'return_on_average_equity': (
            'Net profit return on average equity',
            'profit / ((opening equity + closing equity) / 2)',
        ),
        'government_revenue_dependency': (
            'Government share of recognized revenue',
            'government revenue / total revenue; cash receipts are separate',
        ),
        'top_one_share': (
            'Largest contractor share in the selected award cohort',
            'largest positive award total / total positive awards',
        ),
        'top_five_share': (
            'Top five contractor award share',
            'sum five largest positive contractor awards / total positive awards',
        ),
        'top_ten_share': (
            'Top ten contractor award share',
            'sum ten largest positive contractor awards / total positive awards',
        ),
        'hhi_0_10000': (
            'Observed award concentration on a zero-to-10000 scale',
            '10000 * sum(contractor award share squared)',
        ),
        'cost_variance_paise': (
            'Earned value less actual project cost',
            'EV - AC; requires baseline/progress/cost evidence',
        ),
        'schedule_variance_paise': (
            'Earned value less planned value',
            'EV - PV; monetary schedule variance, not days',
        ),
        'cost_performance_index': (
            'Earned value cost efficiency',
            'EV / AC; not computed from contractor payments',
        ),
        'schedule_performance_index': ('Earned value schedule efficiency', 'EV / PV'),
        'overpaid_paise': (
            'Allocated settled cash above an invoice net claim',
            'sum max(allocated cash - invoice net payable, 0)',
        ),
        'outstanding_paise': (
            'Invoice-cohort remaining balances as of the cutoff',
            'sum max(invoice net payable - known settled allocations, 0)',
        ),
    }
)

STATEMENT_METRICS = {
    'net_profit_margin',
    'gross_profit_margin',
    'current_ratio',
    'debt_to_equity',
    'return_on_average_assets',
    'return_on_average_equity',
    'government_revenue_dependency',
}
AWARD_METRICS = {'top_one_share', 'top_five_share', 'top_ten_share', 'hhi_0_10000'}
EVM_METRICS = {
    'cost_variance_paise',
    'schedule_variance_paise',
    'cost_performance_index',
    'schedule_performance_index',
}
BUDGET_METRICS = {
    'cash_utilization_ratio',
    'certified_expenditure_ratio',
    'award_to_allocation_ratio',
    'fund_release_ratio',
    'cash_budget_variance_paise',
    'unspent_released_paise',
}


def metric_lineage(key: str) -> tuple[list[str], list[str], str, str]:
    if key in STATEMENT_METRICS:
        return (
            ['contractor_financials'],
            [
                'revenue_paise',
                'profit_paise',
                'gross_profit_paise',
                'assets_paise',
                'equity_paise',
                'current_assets_paise',
                'current_liabilities_paise',
                'loans_paise',
                'government_revenue_paise',
            ],
            'contractor financial statement and previous period',
            'contractors',
        )
    if key in AWARD_METRICS or key == 'awarded_contract_paise':
        return (
            ['contracts'],
            ['approved_paise', 'contractor_id'],
            'selected award cohort',
            'evidence/contracts',
        )
    if key in EVM_METRICS:
        return (
            ['projects'],
            [
                'planned_value_paise',
                'earned_value_paise',
                'actual_cost_paise',
                'cost_baseline_id',
                'certified_progress_id',
                'actual_cost_reference',
            ],
            'one evidenced project',
            'evidence/projects',
        )
    if key in BUDGET_METRICS:
        return (
            [
                'budget_allocations',
                'fund_releases',
                'contracts',
                'measurement_entries',
                'financial_transactions',
                'payments',
            ],
            ['amount_paise', 'approved_paise', 'certified_paise', 'status'],
            'selected financial cohort',
            'budgets',
        )
    if key == 'budget_allocation_paise':
        return ['budget_allocations'], ['amount_paise'], 'allocation record', 'evidence/budgets'
    if key in ('fund_release_paise', 'internal_transfers_paise'):
        return (
            ['fund_releases'],
            ['amount_paise', 'accounting_type'],
            'internal release record',
            'evidence/releases',
        )
    if key == 'certified_work_paise':
        return ['measurement_entries'], ['certified_paise'], 'certified measurement', 'evidence/measurements'
    if key in ('net_payable_paise', 'outstanding_paise', 'outstanding_certified_paise', 'overpaid_paise'):
        return (
            ['invoices', 'payment_allocations', 'payments'],
            ['net_paise', 'invoice_id', 'amount_paise', 'status'],
            'invoice cohort, allocations counted once',
            'payments',
        )
    return (
        ['financial_transactions', 'payments'],
        ['amount_paise', 'transaction_type', 'payment_id', 'status'],
        'external cash entry',
        'evidence/transactions',
    )


def metric_registry() -> list[dict[str, Any]]:
    return [
        {
            'id': key,
            'display_name': key.replace('_paise', '').replace('_', ' '),
            'definition': definition,
            'formula': formula,
            'calculation_version': VERSION,
            'source_collections': metric_lineage(key)[0],
            'source_fields': metric_lineage(key)[1],
            'grain': metric_lineage(key)[2],
            'inclusion': (
                'selected dataset, effective period, knowledge cutoff; cash requires settled payment'
            ),
            'exclusion': 'internal transfers excluded from external cash; failed/pending cash excluded',
            'date_field': 'effective_from',
            'financial_year': 'April 1 to March 31',
            'geography': 'project expenditure geography; historical/current basis explicitly selected',
            'returns': (
                'refund/recovery/reversal types reduce external cash once; '
                'never sum payment and ledger copies'
            ),
            'missing_data': 'unavailable denominators and unsupported source fields return null with reason',
            'freshness': (
                'Immutable dataset read model where published; '
                'rebuild explicitly after privileged source corrections'
            ),
            'evidence_query': '/api/v1/intelligence/' + metric_lineage(key)[3] + ' with the identical scope',
        }
        for key, (definition, formula) in METRICS.items()
    ]


def ratio(numerator: int | None, denominator: int | None) -> float | None:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return float(Decimal(numerator) / Decimal(denominator))


class FinancialIntelligence:
    def __init__(self, db: Database[Any], filters: FinancialFilters) -> None:
        self.db = db
        self.filters = filters
        self.dataset_id: str = selected_dataset(db) or ''
        if not self.dataset_id or not db.ecosystem_datasets.find_one(
            {'id': self.dataset_id, 'status': 'ready'}
        ):
            raise HTTPException(404, 'Select a ready government dataset')
        if filters.dataset_id and filters.dataset_id != self.dataset_id:
            raise HTTPException(
                409, 'Filter dataset differs from the active dataset. Select it before querying.'
            )
        self.cutoff = filters.as_of or business_today()
        self.project_ids: list[str] | None = None
        project_query: dict[str, Any] = {'dataset_id': self.dataset_id}
        for source, target in [
            ('scheme_id', 'scheme_id'),
            ('sector', 'sector'),
            ('project_status', 'status'),
            ('rural_urban', 'rural_urban'),
        ]:
            if getattr(filters, source):
                project_query[target] = getattr(filters, source)
        if filters.project_id:
            project_query['id'] = filters.project_id
        if filters.government_level:
            organizations = db.ecosystem_government_organizations.distinct(
                'id',
                {
                    'dataset_id': self.dataset_id,
                    'government_level': filters.government_level,
                },
            )
            project_query['agency_id'] = {'$in': organizations}
        contractor_query: dict[str, Any] = {'dataset_id': self.dataset_id}
        if filters.contractor_category:
            if not db.ecosystem_contractors.find_one(
                {'dataset_id': self.dataset_id, 'entity_type': {'$exists': True}}
            ):
                raise HTTPException(422, 'Contractor entity categories are unavailable in this dataset')
            contractor_query['entity_type'] = filters.contractor_category
        contractor_ids: set[str] | None = None
        if filters.contractor_category:
            contractor_ids = set(db.ecosystem_contractors.distinct('id', contractor_query))
        for kind, field, value in [
            ('registration', 'contractor_class', filters.contractor_classification),
            ('registration', 'status', filters.registration_status),
            ('compliance', 'status', filters.compliance_status),
        ]:
            if value:
                if not db.ecosystem_lifecycle_records.find_one(
                    visible_scope(db, self.dataset_id) | {'record_type': kind}
                ):
                    raise HTTPException(422, f'Historical {kind} evidence is unavailable in this dataset')
                query = visible_scope(db, self.dataset_id) | historical_scope(None, filters.known_as_of)
                query.update(record_type=kind, effective_from={'$lte': self.cutoff.isoformat()})
                matches = db.ecosystem_lifecycle_records.aggregate(
                    [
                        {'$match': query},
                        {'$sort': {'entity_id': 1, 'effective_from': -1, 'revision': -1}},
                        {'$group': {'_id': '$entity_id', 'row': {'$first': '$$ROOT'}}},
                        {'$match': {f'row.payload.{field}': value}},
                        {'$group': {'_id': '$row.contractor_id'}},
                    ]
                )
                found = {row['_id'] for row in matches}
                contractor_ids = found if contractor_ids is None else contractor_ids & found
        if filters.contractor_id:
            contractor_ids = (
                {filters.contractor_id}
                if contractor_ids is None
                else contractor_ids & {filters.contractor_id}
            )
        if contractor_ids is not None:
            project_query['contractor_id'] = {'$in': sorted(contractor_ids)}
        if filters.contract_id or filters.contract_status:
            if filters.contract_status and not db.ecosystem_contracts.find_one(
                {'dataset_id': self.dataset_id, 'status': {'$exists': True}}
            ):
                raise HTTPException(422, 'Contract status evidence is unavailable in this dataset')
            contracts_scope: dict[str, Any] = {
                'dataset_id': self.dataset_id,
                'effective_from': {'$lte': self.cutoff.isoformat()},
            }
            if filters.contract_id:
                contracts_scope['id'] = filters.contract_id
            if filters.contract_status:
                contracts_scope['status'] = filters.contract_status
            if filters.known_as_of:
                contracts_scope['recorded_at'] = {'$lte': filters.known_as_of.isoformat()}
            projects = db.ecosystem_contracts.distinct('project_id', contracts_scope)
            project_query.setdefault('$and', []).append({'id': {'$in': projects}})
        if len(project_query) > 1:
            self.project_ids = db.ecosystem_projects.distinct('id', project_query)
        self._validate_geography()
        self.materialization = db.intelligence_read_models.find_one(
            {'dataset_id': self.dataset_id, 'status': 'ready'}
        )
        self.cash_collection = (
            db.intelligence_cash if self.materialization else db.ecosystem_financial_transactions
        )

    def _validate_geography(self) -> None:
        f = self.filters
        for identity, field in [(f.district_id, 'district'), (f.location_id, 'location')]:
            if identity:
                row = self.db.ecosystem_geographic_regions.find_one(
                    {'dataset_id': self.dataset_id, 'id': identity}
                )
                if not row or f.state_id and row.get('state_id') != f.state_id:
                    raise HTTPException(422, f'{field} is incompatible with the selected dataset/state')
                if f.district_id and field == 'location' and row.get('district_id') != f.district_id:
                    raise HTTPException(422, 'Location does not belong to the selected district')

    def scope(self, kind: str, period: bool = True) -> dict[str, Any]:
        if kind not in SOURCES:
            raise HTTPException(422, 'Unsupported analytical evidence source')
        f = self.filters
        clauses: list[dict[str, Any]] = []
        query: dict[str, Any] = {'dataset_id': self.dataset_id}
        bounds: dict[str, str] = {'$lte': self.cutoff.isoformat()}
        if period:
            starts = [f.date_from.isoformat()] if f.date_from else []
            ends = [bounds['$lte'], f.date_to.isoformat()] if f.date_to else [bounds['$lte']]
            if f.financial_year:
                starts.append(f'{f.financial_year}-04-01')
                ends.append(f'{f.financial_year + 1}-03-31')
            if f.calendar_year:
                starts.append(f'{f.calendar_year}-01-01')
                ends.append(f'{f.calendar_year}-12-31')
            if starts:
                bounds['$gte'] = max(starts)
            bounds['$lte'] = min(ends)
        query['effective_from'] = bounds
        if f.known_as_of:
            query['recorded_at'] = {'$lte': f.known_as_of.isoformat()}
        for field in ('agency_id', 'department_id', 'contract_id', 'district_id', 'location_id'):
            value = getattr(f, field)
            if value:
                if field == 'contract_id' and kind in ('budgets', 'releases', 'projects', 'tenders'):
                    continue
                query['id' if field == 'contract_id' and kind == 'contracts' else field] = value
        if f.state_id:
            query['current_state_id' if f.geography_basis == 'current_project' else 'state_id'] = f.state_id
        if f.contractor_id and kind not in ('budgets', 'releases', 'tenders'):
            query['contractor_id'] = f.contractor_id
        if self.project_ids is not None:
            query['id' if kind == 'projects' else 'project_id'] = {'$in': self.project_ids}
        if f.project_id:
            clauses.append({'id' if kind == 'projects' else 'project_id': f.project_id})
        if f.contract_status:
            contracts = self.db.ecosystem_contracts.distinct(
                'id',
                {
                    'dataset_id': self.dataset_id,
                    'status': f.contract_status,
                },
            )
            if kind not in ('budgets', 'releases', 'projects', 'tenders'):
                clauses.append({'id' if kind == 'contracts' else 'contract_id': {'$in': contracts}})
        if period and (f.month or f.quarter):
            months = (
                [f.month]
                if f.month
                else list(range((int(f.quarter or 1) - 1) * 3 + 1, int(f.quarter or 1) * 3 + 1))
            )
            clauses.append({'$expr': {'$in': [{'$toInt': {'$substr': ['$effective_from', 5, 2]}}, months]}})
        if kind == 'payments' and f.payment_status:
            query['status'] = f.payment_status
        if kind == 'transactions' and f.transaction_type:
            query['transaction_type'] = f.transaction_type
        amount_field = SOURCES[kind][1]
        if amount_field and (f.amount_min is not None or f.amount_max is not None):
            query[amount_field] = {}
            if f.amount_min is not None:
                query[amount_field]['$gte'] = f.amount_min
            if f.amount_max is not None:
                query[amount_field]['$lte'] = f.amount_max
        if clauses:
            query['$and'] = clauses
        return query

    def cash_pipeline(self) -> list[dict[str, Any]]:
        f = self.filters
        if self.materialization:
            query = self.scope('transactions') | {
                '_build_id': self.materialization['build_id'],
                '_payment_status': f.payment_status or 'settled',
                '_payment_effective_from': {'$lte': self.cutoff.isoformat()},
            }
            if f.known_as_of:
                query['_payment_recorded_at'] = {'$lte': f.known_as_of.isoformat()}
            return [{'$match': query}]
        return [
            {'$match': self.scope('transactions')},
            {
                '$lookup': {
                    'from': 'ecosystem_payments',
                    'localField': 'payment_id',
                    'foreignField': 'id',
                    'as': '_payments',
                }
            },
            {
                '$set': {
                    '_payments': {
                        '$filter': {
                            'input': '$_payments',
                            'as': 'payment',
                            'cond': {
                                '$and': [
                                    {'$eq': ['$$payment.dataset_id', self.dataset_id]},
                                    {'$eq': ['$$payment.status', 'settled']},
                                    *(
                                        [{'$eq': ['$$payment.status', f.payment_status]}]
                                        if f.payment_status
                                        else []
                                    ),
                                    {'$lte': ['$$payment.effective_from', self.cutoff.isoformat()]},
                                    *(
                                        [{'$lte': ['$$payment.recorded_at', f.known_as_of.isoformat()]}]
                                        if f.known_as_of
                                        else []
                                    ),
                                ]
                            },
                        }
                    }
                }
            },
            {'$match': {'_payments.0': {'$exists': True}, 'transaction_type': {'$in': EXTERNAL}}},
            {
                '$set': {
                    '_net_paise': {
                        '$cond': [
                            {'$in': ['$transaction_type', INCOMING]},
                            {'$multiply': [-1, {'$abs': '$amount_paise'}]},
                            '$amount_paise',
                        ]
                    }
                }
            },
        ]

    def total(self, kind: str) -> int | None:
        if self.filters.payment_status or self.filters.transaction_type:
            return None
        collection, field = SOURCES[kind]
        if not field:
            return None
        rows = list(
            self.db[f'ecosystem_{collection}'].aggregate(
                [
                    {'$match': self.scope(kind)},
                    {'$group': {'_id': None, 'value': {'$sum': f'${field}'}}},
                ]
            )
        )
        return int(rows[0]['value']) if rows else None

    def expenditure(self) -> dict[str, Any]:
        groups: dict[str, Any] = {
            '_id': None,
            'net_disbursements_paise': {'$sum': '$_net_paise'},
            'eligible_transactions': {'$sum': 1},
        }
        for key, types in [
            ('gross_disbursements_paise', ['final_expenditure', 'external_payment']),
            ('refunds_paise', ['refund']),
            ('recoveries_paise', ['recovery']),
            ('reversals_paise', ['reversal']),
        ]:
            groups[key] = {
                '$sum': {'$cond': [{'$in': ['$transaction_type', types]}, {'$abs': '$amount_paise'}, 0]}
            }
        result = list(self.cash_collection.aggregate(self.cash_pipeline() + [{'$group': groups}]))
        metrics = result[0] if result else {key: 0 for key in groups if key != '_id'}
        metrics.pop('_id', None)
        return metrics

    def evidence(self, kind: str) -> dict[str, Any]:
        f = self.filters
        if kind == 'transactions':
            pipeline = self.cash_pipeline()
            if f.after:
                pipeline.append({'$match': {'id': {'$gt': f.after}}})
            pipeline += [
                {'$sort': {'id': 1}},
                {'$limit': f.limit + 1},
                {
                    '$project': {
                        '_id': 0,
                        '_payments': 0,
                        '_build_id': 0,
                        '_payment_status': 0,
                        '_payment_effective_from': 0,
                        '_payment_recorded_at': 0,
                    }
                },
            ]
            rows = list(self.cash_collection.aggregate(pipeline))
        else:
            query = self.scope(kind)
            if f.after:
                query.setdefault('$and', []).append({'id': {'$gt': f.after}})
            rows = list(
                self.db[f'ecosystem_{SOURCES[kind][0]}']
                .find(query, {'_id': 0})
                .sort('id', 1)
                .limit(f.limit + 1)
            )
        return {
            'items': rows[: f.limit],
            'next_cursor': rows[f.limit - 1]['id'] if len(rows) > f.limit else None,
        }

    def ranking(self) -> list[dict[str, Any]]:
        group = self.filters.group_by
        pipeline = self.cash_pipeline()
        if group in ('scheme_id', 'sector', 'rural_urban') and self.materialization:
            key: Any = f'${group}'
        elif group in ('scheme_id', 'sector', 'rural_urban'):
            pipeline += [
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
                                        'cond': {'$eq': ['$$p.dataset_id', self.dataset_id]},
                                    }
                                },
                                0,
                            ]
                        }
                    }
                },
            ]
            key = f'$_project.{group}'
        elif group == 'month':
            key = {'$substr': ['$effective_from', 0, 7]}
        elif group == 'financial_year':
            key = '$financial_year'
        else:
            key = (
                '$current_state_id'
                if group == 'state_id' and self.filters.geography_basis == 'current_project'
                else f'${group}'
            )
        rows = list(
            self.cash_collection.aggregate(
                pipeline
                + [
                    {'$group': {'_id': key, 'amount_paise': {'$sum': '$_net_paise'}, 'records': {'$sum': 1}}},
                    {'$sort': {'amount_paise': -1, '_id': 1}},
                    {'$limit': self.filters.limit},
                ]
            )
        )

        names_collection = {
            'state_id': 'geographic_regions',
            'district_id': 'geographic_regions',
            'location_id': 'geographic_regions',
            'agency_id': 'government_organizations',
            'department_id': 'government_organizations',
            'contractor_id': 'contractors',
            'project_id': 'projects',
            'scheme_id': 'government_schemes',
        }.get(group)
        names = {}
        if names_collection:
            names = {
                row['id']: row.get('name', row['id'])
                for row in self.db['ecosystem_' + names_collection].find(
                    {'dataset_id': self.dataset_id, 'id': {'$in': [row['_id'] for row in rows]}},
                    {'_id': 0, 'id': 1, 'name': 1},
                )
            }
        return [row | {'name': names.get(row['_id'], row['_id'])} for row in rows]

    def budget(self) -> dict[str, Any]:
        allocation = self.total('budgets')
        released = self.total('releases')
        awards = self.total('contracts')
        certified = self.total('measurements')
        paid = self.expenditure()['net_disbursements_paise']
        return {
            'budget_allocation_paise': allocation,
            'fund_release_paise': released,
            'awarded_contract_paise': awards,
            'certified_work_paise': certified,
            'actual_external_cash_paise': paid,
            'cash_utilization_ratio': ratio(paid, allocation),
            'certified_expenditure_ratio': ratio(certified, allocation),
            'award_to_allocation_ratio': ratio(awards, allocation),
            'fund_release_ratio': ratio(released, allocation),
            'cash_budget_variance_paise': paid - allocation if allocation is not None else None,
            'unspent_released_paise': released - paid if released is not None else None,
            'original_appropriation_paise': None,
            'revised_appropriation_paise': None,
            'available_uncommitted_budget_paise': None,
            'basis': (
                'Source records effective in the selected period; awards are not active commitment balances.'
            ),
            'unavailable_reason': (
                'Original/revised appropriations, amendments and '
                'active commitment schedules are not supplied.'
            ),
        }
