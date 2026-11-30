import { useCallback, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { AsyncState } from '../components/AsyncState';
import { DataTable } from '../components/DataTable';
import { PageHeader } from '../components/PageHeader';
import { useApi } from '../hooks/useApi';
import { formatMoney } from '../lib';
import { api } from '../services/api';
import { LifecyclePanel } from '../components/LifecyclePanel';
import { ForensicProfile } from '../components/ForensicProfile';
import { InvestigationProfile } from '../components/InvestigationProfile';

const tabs = [
  ['Overview', null],
  ['Identity and credentials', 'credentials'],
  ['Ownership', 'ownership'],
  ['Financial statements', 'financials'],
  ['Geographic operations', 'addresses'],
  ['Projects', 'projects'],
  ['Procurement', 'bids'],
  ['Contracts', 'contracts'],
  ['Measurements', 'measurements'],
  ['Inspections', 'inspections'],
  ['Invoices', 'invoices'],
  ['Payments', 'payments'],
  ['Timeline', 'timeline'],
  ['Documents', 'documents'],
];
const referenceKinds = {
  contractor_id: 'contractors',
  project_id: 'projects',
  agency_id: 'agencies',
  department_id: 'departments',
  parent_department: 'departments',
  contract_id: 'contracts',
  invoice_id: 'invoices',
  tender_id: 'tenders',
  person_id: 'persons',
  payment_id: 'payments',
  state_id: 'geography',
  registered_state_id: 'geography',
  location_id: 'geography',
  district_id: 'geography',
  measurement_id: 'measurements',
};
export function entityPath(kind, id) {
  return ['contractors', 'agencies', 'departments', 'projects'].includes(kind)
    ? `/${kind}/${encodeURIComponent(id)}`
    : `/government/${kind}/${encodeURIComponent(id)}`;
}

export default function IntelligenceProfile({ kind }) {
  const { identity } = useParams();
  const [params, setParams] = useSearchParams();
  const asOf = params.get('as_of') || '';
  const [section, setSection] = useState(null);
  const [cursor, setCursor] = useState('');
  const query = params.toString();
  const fetchOverview = useCallback(
    (signal) => api.get(`/api/v1/ecosystem/profile/${kind}/${identity}?${query}`, { signal }),
    [kind, identity, query],
  );
  const summary = useApi(fetchOverview, [kind, identity, query]);
  const field = {
    contractors: 'contractor_id',
    agencies: 'agency_id',
    departments: 'department_id',
    projects: 'project_id',
  }[kind];
  const fetchRows = useCallback(
    (signal) =>
      section
        ? api.get(
            `/api/v1/ecosystem/${section}?${query}&${new URLSearchParams({ [field]: identity, ...(cursor ? { after: cursor } : {}), limit: '25' })}`,
            { signal },
          )
        : Promise.resolve(null),
    [section, query, field, identity, cursor],
  );
  const records = useApi(fetchRows, [section, query, field, identity, cursor]);
  function value(key, item) {
    if (item == null) return 'Not recorded';
    if (Array.isArray(item) && key.endsWith('state_ids'))
      return item.map((id) => (
        <Link
          key={id}
          className="button subtle"
          to={`/government/geography/${encodeURIComponent(id)}?${query}`}
        >
          {summary.data?.geography_labels?.[id] || id}
        </Link>
      ));
    if (referenceKinds[key] && typeof item === 'string')
      return <Link to={`${entityPath(referenceKinds[key], item)}?${query}`}>{item}</Link>;
    if (key.endsWith('_paise')) return formatMoney(item);
    return typeof item === 'object' ? JSON.stringify(item) : String(item ?? 'Unavailable');
  }
  return (
    <div className="intelligence-profile">
      <PageHeader
        eyebrow="Synthetic government intelligence"
        title={summary.data?.entity?.name || identity}
        description={kind}
      />
      <div className="heading-actions">
        <Link
          className="button subtle"
          to={`/investigations?${new URLSearchParams({ [kind === 'contractors' ? 'contractor' : kind === 'projects' ? 'project' : kind === 'agencies' ? 'agency' : 'department_id']: identity })}`}
        >
          Related investigation cases
        </Link>
        <Link
          className="button subtle"
          to={`/intelligence/${kind === 'contractors' ? 'contractors' : 'expenditure'}?${new URLSearchParams({ [field]: identity, ...(asOf ? { as_of: asOf } : {}) })}`}
        >
          Financial intelligence
        </Link>
        <Link
          className="button subtle"
          to={`/compliance?${new URLSearchParams({ [field]: identity, ...(asOf ? { as_of: asOf } : {}) })}`}
        >
          Compliance cases
        </Link>
        <Link
          className="button subtle"
          to={`/documents?${new URLSearchParams({ [field]: identity, ...(asOf ? { as_of: asOf } : {}) })}`}
        >
          Document revisions
        </Link>
      </div>
      <InvestigationProfile kind={kind} identity={identity} />
      {kind === 'contractors' && (
        <LifecyclePanel
          identity={identity}
          asOf={asOf}
          knownAsOf={params.get('known_as_of') || ''}
        />
      )}
      <label>
        Historical date
        <input
          type="date"
          value={asOf}
          onChange={(event) => {
            const next = new URLSearchParams(params);
            event.target.value ? next.set('as_of', event.target.value) : next.delete('as_of');
            setParams(next);
            setCursor('');
          }}
        />
      </label>
      <label>
        Known by
        <input
          type="date"
          value={params.get('known_as_of') || ''}
          onChange={(event) => {
            const next = new URLSearchParams(params);
            event.target.value
              ? next.set('known_as_of', event.target.value)
              : next.delete('known_as_of');
            setParams(next);
            setCursor('');
          }}
        />
      </label>
      <label>
        Financial year beginning
        <input
          type="number"
          min="2011"
          max="2026"
          value={params.get('financial_year') || ''}
          onChange={(event) => {
            const next = new URLSearchParams(params);
            event.target.value
              ? next.set('financial_year', event.target.value)
              : next.delete('financial_year');
            setParams(next);
            setCursor('');
          }}
        />
      </label>
      <AsyncState loading={summary.loading} error={summary.error} onRetry={summary.retry} />
      {summary.data && (
        <>
          <p>
            Dataset {summary.data.dataset_id} · {summary.data.notice}
          </p>
          <div className="metric-grid">
            {Object.entries(summary.data.metrics).map(([key, item]) => (
              <article className="metric-card" key={key}>
                <span>
                  {{
                    awarded_paise: 'Awarded contract value',
                    certified_paise: 'Certified work',
                    paid_paise: 'Government payments',
                    outstanding_paise: 'Outstanding certified dues',
                    associated_agencies: 'Connected agencies',
                  }[key] || key.replaceAll('_', ' ')}
                </span>
                <strong>{value(key, item)}</strong>
              </article>
            ))}
          </div>
          {kind === 'contractors' && <ForensicProfile identity={identity} />}
          <nav className="profile-tabs" aria-label="Intelligence sections">
            {tabs.map(([title, key]) => (
              <button
                key={title}
                className={`button ${section === key ? 'primary' : 'subtle'}`}
                aria-pressed={section === key}
                onClick={() => {
                  setSection(key);
                  setCursor('');
                }}
              >
                {title}
              </button>
            ))}
          </nav>
          <section className="panel">
            {!section ? (
              <>
                <h2>Business and historical context</h2>
                <dl>
                  {Object.entries(summary.data.entity).map(([key, item]) => (
                    <div key={key}>
                      <dt>{key.replaceAll('_', ' ')}</dt>
                      <dd>{value(key, item)}</dd>
                    </div>
                  ))}
                </dl>
                <h2>Regional payments</h2>
                <ul>
                  {summary.data.regions.map((row) => (
                    <li key={row._id || 'unknown'}>
                      {row._id ? (
                        <Link
                          to={`/government/projects?state_id=${encodeURIComponent(row._id)}&${query}`}
                        >
                          {summary.data.geography_labels?.[row._id] || row._id}
                        </Link>
                      ) : (
                        'Geography unavailable'
                      )}{' '}
                      · {formatMoney(row.amount_paise)}
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <>
                {records.data?.scope_notice && <p role="status">{records.data.scope_notice}</p>}
                <AsyncState
                  loading={records.loading}
                  error={records.error}
                  onRetry={records.retry}
                />
                {records.data?.items?.length === 0 && (
                  <p>No supporting records are available for this entity and historical scope.</p>
                )}
                {records.data?.items?.length > 0 && (
                  <DataTable
                    label={section}
                    rows={records.data.items}
                    rowKey={(row) => row.id}
                    columns={[
                      {
                        key: 'id',
                        label: 'Record',
                        render: (row) => (
                          <Link
                            to={`${entityPath(row.source_kind || section, row.source_id || row.id)}?${query}`}
                          >
                            {row.name || row.id}
                          </Link>
                        ),
                      },
                      ...[
                        'event',
                        'effective_from',
                        'financial_year',
                        'agency_id',
                        'contractor_id',
                        'credential_type',
                        'status',
                        'amount_paise',
                        'approved_paise',
                        'revenue_paise',
                        'profit_paise',
                        'net_paise',
                      ]
                        .filter((key) => records.data.items.some((row) => row[key] != null))
                        .slice(0, 5)
                        .map((key) => ({
                          key,
                          label: key.replaceAll('_', ' ').replace('paise', '(INR)'),
                          render: (row) => value(key, row[key]),
                        })),
                    ]}
                  />
                )}
                {records.data?.next_cursor && (
                  <button onClick={() => setCursor(records.data.next_cursor)}>Next page</button>
                )}
              </>
            )}
          </section>
        </>
      )}
    </div>
  );
}
