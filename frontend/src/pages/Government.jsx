import { useCallback, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { api } from '../services/api';
import { useApi } from '../hooks/useApi';
import { AsyncState } from '../components/AsyncState';
import { PageHeader } from '../components/PageHeader';
import { entityPath } from './IntelligenceProfile';

const kinds = [
  'contractors',
  'agencies',
  'projects',
  'tenders',
  'contracts',
  'invoices',
  'transactions',
  'measurements',
  'inspections',
  'persons',
  'schemes',
  'budgets',
  'funds',
  'credentials',
  'financials',
  'ownership',
  'bids',
  'payments',
  'timeline',
  'geography',
  'departments',
  'allocations',
];
const links = {
  contractor_id: 'contractors',
  agency_id: 'agencies',
  parent_department: 'agencies',
  department_id: 'agencies',
  project_id: 'projects',
  tender_id: 'tenders',
  contract_id: 'contracts',
  invoice_id: 'invoices',
  measurement_id: 'measurements',
  inspection_id: 'inspections',
  person_id: 'persons',
  scheme_id: 'schemes',
  budget_allocation_id: 'budgets',
  payment_id: 'payments',
  winning_bid_id: 'bids',
  state_id: 'geography',
  district_id: 'geography',
  location_id: 'geography',
  parent_geographic_id: 'geography',
};

export default function Government() {
  const { kind = 'contractors', identity } = useParams();
  const [params] = useSearchParams();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [asOf, setAsOf] = useState(params.get('as_of') || '');
  const [cursor, setCursor] = useState('');
  const [searchAll, setSearchAll] = useState(false);
  const filter = params.toString();
  const fetcher = useCallback(
    (signal) =>
      api.get(
        `/api/v1/ecosystem/${searchAll && query.length >= 2 ? 'search/all' : `${kind}${identity ? `/${encodeURIComponent(identity)}` : ''}`}?${new URLSearchParams(filter)}&${new URLSearchParams({ q: query, ...(cursor ? { after: cursor } : {}), ...(asOf ? { as_of: asOf } : {}) })}`,
        { signal },
      ),
    [kind, identity, query, cursor, asOf, filter, searchAll],
  );
  const result = useApi(fetcher, [kind, identity, query, cursor, asOf, filter, searchAll]);
  const row = identity && !result.data?.groups ? result.data : null;
  const relatedField = {
    contractors: 'contractor_id',
    agencies: 'agency_id',
    projects: 'project_id',
    contracts: 'contract_id',
    invoices: 'invoice_id',
    tenders: 'tender_id',
    payments: 'payment_id',
    geography: row?.entity_type === 'district' ? 'district_id' : 'state_id',
  }[kind];
  return (
    <>
      <PageHeader
        eyebrow="Synthetic demonstration"
        title="Government intelligence"
        description="Trace linked procurement records and their recorded financial amounts."
      />
      <nav aria-label="Government registries">
        {kinds.map((item) => (
          <Link
            key={item}
            className="button"
            to={`/government/${item}?${new URLSearchParams({ ...(asOf ? { as_of: asOf } : {}) })}`}
          >
            {item}
          </Link>
        ))}
      </nav>
      <section className="card">
        <label>
          <input
            type="checkbox"
            checked={searchAll}
            onChange={(event) => {
              setSearchAll(event.target.checked);
              setCursor('');
            }}
          />
          Search all registries (at least two characters)
        </label>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            setQuery(search);
            setCursor('');
          }}
        >
          <label>
            Search records
            <input value={search} onChange={(event) => setSearch(event.target.value)} />
          </label>
          <label>
            Records available on
            <input
              type="date"
              value={asOf}
              onChange={(event) => {
                setAsOf(event.target.value);
                setCursor('');
              }}
            />
          </label>
          <button type="submit">Search</button>
        </form>
        <AsyncState loading={result.loading} error={result.error} />
        {row && (
          <>
            <h2>{row.name || row.id}</h2>
            <dl>
              {Object.entries(row).map(([key, value]) => (
                <div key={key}>
                  <dt>{key.replaceAll('_', ' ')}</dt>
                  <dd>
                    {links[key] && value ? (
                      <Link
                        to={`${entityPath(links[key], value)}?${new URLSearchParams({ ...(asOf ? { as_of: asOf } : {}) })}`}
                      >
                        {value}
                      </Link>
                    ) : typeof value === 'object' ? (
                      JSON.stringify(value)
                    ) : (
                      String(value)
                    )}
                  </dd>
                </div>
              ))}
            </dl>
            {relatedField && (
              <nav aria-label="Related records">
                {kinds
                  .filter((item) =>
                    (
                      ({
                        contractors: [
                          'contracts',
                          'invoices',
                          'payments',
                          'transactions',
                          'credentials',
                          'financials',
                          'ownership',
                          'bids',
                          'timeline',
                          'geography',
                          'departments',
                          'allocations',
                          'measurements',
                          'inspections',
                        ],
                        agencies: [
                          'projects',
                          'tenders',
                          'contracts',
                          'invoices',
                          'payments',
                          'transactions',
                        ],
                        projects: [
                          'contracts',
                          'tenders',
                          'budgets',
                          'funds',
                          'invoices',
                          'payments',
                          'transactions',
                          'measurements',
                          'inspections',
                        ],
                        contracts: [
                          'invoices',
                          'payments',
                          'transactions',
                          'measurements',
                          'inspections',
                        ],
                        invoices: ['payments', 'transactions'],
                        tenders: ['bids', 'contracts'],
                        payments: ['allocations'],
                        geography: ['projects', 'geography', 'transactions'],
                      })[kind] || []
                    ).includes(item),
                  )
                  .map((item) => (
                    <Link
                      className="button"
                      key={item}
                      to={`/government/${item}?${relatedField}=${encodeURIComponent(row.id)}&${new URLSearchParams({ ...(asOf ? { as_of: asOf } : {}) })}`}
                    >
                      {item}
                    </Link>
                  ))}
              </nav>
            )}
          </>
        )}
        {result.data?.groups &&
          Object.entries(result.data.groups).map(([group, records]) => (
            <section key={group}>
              <h2>{group}</h2>
              <ul>
                {records.items.map((record) => (
                  <li key={record.id}>
                    <Link to={entityPath(group, record.id)}>{record.name || record.id}</Link>
                  </li>
                ))}
              </ul>
              {records.next_cursor && (
                <button onClick={() => setCursor(records.next_cursor)}>More {group}</button>
              )}
            </section>
          ))}
        {!identity && result.data?.items && (
          <>
            <h2>{kind}</h2>
            {!result.data.items.length && <p>No matching records. Adjust your search or date.</p>}
            <ul>
              {result.data.items.map((item) => (
                <li key={item.id}>
                  <Link
                    to={`${entityPath(kind, item.id)}?${new URLSearchParams({ ...(asOf ? { as_of: asOf } : {}) })}`}
                  >
                    {item.name || item.id}
                  </Link>
                </li>
              ))}
            </ul>
            {result.data.next_cursor && (
              <button onClick={() => setCursor(result.data.next_cursor)}>Next page</button>
            )}
          </>
        )}
      </section>
    </>
  );
}
