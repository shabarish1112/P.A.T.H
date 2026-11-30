import { useCallback, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { AsyncState } from '../components/AsyncState';
import { DataTable } from '../components/DataTable';
import { PageHeader } from '../components/PageHeader';
import { FinancialActions } from '../components/FinancialActions';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import { formatMoney } from '../lib';

export const INTELLIGENCE_MODULES = {
  expenditure: 'National expenditure',
  budgets: 'Budget intelligence',
  'fund-flow': 'Fund flow',
  contractors: 'Contractor finances',
  procurement: 'Procurement intelligence',
  'project-performance': 'Project performance',
  payments: 'Payment intelligence',
  reconciliation: 'Reconciliation',
  relationships: 'Relationships',
  risk: 'Financial risk',
  'data-quality': 'Analytical data quality',
};
const sourceKinds = {
  expenditure: 'transactions',
  budgets: 'budgets',
  contractors: 'financials',
  procurement: 'bids',
  'project-performance': 'projects',
  payments: 'invoices',
  'fund-flow': 'transactions',
  relationships: 'contracts',
};
const references = {
  contractor_id: 'contractors',
  agency_id: 'agencies',
  department_id: 'departments',
  project_id: 'projects',
  contract_id: 'contracts',
  tender_id: 'tenders',
  invoice_id: 'invoices',
};
const inputs = {
  financial_year: 'Financial year starts (April)',
  calendar_year: 'Calendar year',
  quarter: 'Calendar quarter',
  month: 'Calendar month',
  date_from: 'From date',
  date_to: 'Through date',
  as_of: 'Effective as of',
  known_as_of: 'Known as of',
  agency_id: 'Agency ID',
  scheme_id: 'Scheme ID',
  contractor_id: 'Contractor ID',
  project_id: 'Project ID',
  contract_id: 'Contract ID',
  contractor_category: 'Contractor entity category',
  contractor_classification: 'Contractor classification',
  registration_status: 'Registration status',
  project_status: 'Project status',
  contract_status: 'Contract status',
  transaction_type: 'Transaction type',
  payment_status: 'Payment status',
  compliance_status: 'Compliance status',
  amount_min: 'Minimum amount (paise)',
  amount_max: 'Maximum amount (paise)',
};
function display(key, value) {
  if (value == null) return 'Unavailable: insufficient source evidence';
  if (key.endsWith('_paise') && typeof value === 'number') return formatMoney(value);
  if (Array.isArray(value))
    return value
      .map((item) => (typeof item === 'object' ? JSON.stringify(item) : item))
      .join(' · ');
  if (typeof value === 'object') return JSON.stringify(value);
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  return String(value);
}
export default function FinancialIntelligence() {
  const { module = 'expenditure' } = useParams();
  const [params, setParams] = useSearchParams();
  const query = params.toString();
  const [exportError, setExportError] = useState(null);
  const load = useCallback(
    (signal) => api.get(`/api/v1/intelligence/${module}?${query}`, { signal }),
    [module, query],
  );
  const state = useApi(load, [module, query]);
  const loadOptions = useCallback(
    (signal) => api.get(`/api/v1/intelligence/options?${query}`, { signal }),
    [query],
  );
  const options = useApi(loadOptions, [query]);
  const row = state.data;
  const geography = options.data?.geography || [];
  const change = (key, value) => {
    const next = new URLSearchParams(params);
    value ? next.set(key, value) : next.delete(key);
    if (key !== 'after') next.delete('after');
    if (key === 'state_id') {
      next.delete('district_id');
      next.delete('location_id');
    }
    if (key === 'district_id') next.delete('location_id');
    setParams(next);
  };
  const drillDown = (value) => {
    if (value == null) return;
    const key = params.get('group_by') || 'state_id';
    const next = new URLSearchParams(params);
    next.delete('after');
    if (key === 'month') {
      const [year, month] = String(value).split('-');
      next.set('calendar_year', year);
      next.set('month', String(Number(month)));
      next.delete('quarter');
    } else if (key === 'financial_year') {
      next.set(key, String(value).slice(0, 4));
    } else {
      change(key, value);
      return;
    }
    setParams(next);
  };
  async function download(format = 'export') {
    setExportError(null);
    try {
      const text = await api.get(`/api/v1/intelligence/${module}/${format}?${query}`);
      const url = URL.createObjectURL(
        new Blob([text], {
          type: format === 'report' ? 'text/html;charset=utf-8' : 'text/csv;charset=utf-8',
        }),
      );
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `synthetic-${module}.${format === 'report' ? 'html' : 'csv'}`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      setExportError(error);
    }
  }
  const records = row?.evidence?.items || row?.items || row?.indicators || row?.edges || [];
  const columns = [
    ...new Set([
      'id',
      'effective_from',
      '_net_paise',
      'amount_paise',
      'net_paise',
      'outstanding_paise',
      'agency_id',
      'contractor_id',
      'project_id',
      'invoice_id',
      ...records.flatMap((record) => Object.keys(record)),
    ]),
  ]
    .filter(
      (key) =>
        records.some((record) => key in record) &&
        !['dataset_id', 'source_version_id'].includes(key) &&
        (!key.startsWith('_') || key === '_net_paise'),
    )
    .slice(0, 8);
  return (
    <>
      <PageHeader
        eyebrow="Synthetic financial intelligence"
        title={INTELLIGENCE_MODULES[module] || 'Intelligence'}
        description="Financial definitions, historical scope and supporting records stay together."
        actions={
          <>
            <button className="button" onClick={() => download('export')}>
              Export scoped CSV
            </button>
            <button className="button subtle" onClick={() => download('report')}>
              Download printable report
            </button>
          </>
        }
      />
      <nav className="heading-actions" aria-label="Intelligence modules">
        {Object.entries(INTELLIGENCE_MODULES).map(([key, title]) => (
          <Link
            key={key}
            className="button subtle"
            aria-current={key === module ? 'page' : undefined}
            to={`/intelligence/${key}?${query}`}
          >
            {title}
          </Link>
        ))}
      </nav>
      <details className="panel">
        <summary>
          Shared analytical filters (
          {[...params].filter(([key]) => !['after', 'limit', 'group_by'].includes(key)).length}{' '}
          active)
        </summary>
        <p>
          Geography describes project expenditure. Quarters are calendar quarters; financial years
          start in April. Monetary ranges use paise.
        </p>
        <form
          key={query}
          className="intelligence-filters"
          onSubmit={(event) => {
            event.preventDefault();
            const next = new URLSearchParams();
            for (const [key, value] of new FormData(event.currentTarget))
              if (value) next.set(key, value);
            setParams(next);
          }}
        >
          {['state_id', 'district_id', 'location_id'].map((key) => (
            <label key={key}>
              {
                {
                  state_id: 'State / union territory',
                  district_id: 'District',
                  location_id: 'City / rural location',
                }[key]
              }
              <select
                name={key}
                value={params.get(key) || ''}
                onChange={(event) => change(key, event.target.value)}
              >
                <option value="">All</option>
                {geography
                  .filter((place) =>
                    key === 'state_id'
                      ? ['state', 'union_territory'].includes(place.entity_type)
                      : key === 'district_id'
                        ? place.entity_type === 'district'
                        : ['city', 'village'].includes(place.entity_type),
                  )
                  .map((place) => (
                    <option key={place.id} value={place.id}>
                      {place.name}
                    </option>
                  ))}
              </select>
            </label>
          ))}
          <label>
            Geographic basis
            <select
              name="geography_basis"
              defaultValue={params.get('geography_basis') || 'historical_project'}
            >
              <option value="historical_project">Jurisdiction at record date</option>
              <option value="current_project">Current jurisdiction mapping</option>
            </select>
          </label>
          <label>
            Department
            <select name="department_id" defaultValue={params.get('department_id') || ''}>
              <option value="">All</option>
              {options.data?.departments?.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Sector
            <select name="sector" defaultValue={params.get('sector') || ''}>
              <option value="">All</option>
              {options.data?.sectors?.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label>
            Government level
            <select name="government_level" defaultValue={params.get('government_level') || ''}>
              <option value="">All</option>
              {['union', 'state', 'local'].map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label>
            Urban / rural
            <select name="rural_urban" defaultValue={params.get('rural_urban') || ''}>
              <option value="">All</option>
              <option>urban</option>
              <option>rural</option>
            </select>
          </label>
          {Object.entries(inputs).map(([key, title]) => (
            <label key={key}>
              {title}
              <input
                name={key}
                type={
                  key.includes('date') || key.endsWith('as_of')
                    ? 'date'
                    : [
                          'financial_year',
                          'calendar_year',
                          'quarter',
                          'month',
                          'amount_min',
                          'amount_max',
                        ].includes(key)
                      ? 'number'
                      : 'text'
                }
                defaultValue={params.get(key) || ''}
                maxLength={100}
              />
            </label>
          ))}
          <label>
            Group expenditure by
            <select name="group_by" defaultValue={params.get('group_by') || 'state_id'}>
              {[
                'state_id',
                'district_id',
                'location_id',
                'department_id',
                'agency_id',
                'scheme_id',
                'sector',
                'contractor_id',
                'project_id',
                'rural_urban',
                'month',
                'financial_year',
              ].map((key) => (
                <option key={key} value={key}>
                  {key.replaceAll('_', ' ')}
                </option>
              ))}
            </select>
          </label>
          <button className="button">Apply shared filters</button>
          <button type="button" className="button subtle" onClick={() => setParams({})}>
            Reset all filters
          </button>
        </form>
        {options.data?.notice && <p className="muted">{options.data.notice}</p>}
        {options.error && <p role="alert">{options.error.message}</p>}
        <div className="heading-actions">
          {[...params]
            .filter(([key]) => !['after', 'limit'].includes(key))
            .map(([key, value]) => (
              <button className="button subtle" key={key} onClick={() => change(key, '')}>
                {key.replaceAll('_', ' ')}: {value} ×
              </button>
            ))}
        </div>
      </details>
      <Link className="button subtle" to={`/transactions?${query || 'group_by=state_id'}`}>
        Open equivalent scoped ledger
      </Link>
      {exportError && <p role="alert">{exportError.message}</p>}
      <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
        {row && (
          <>
            <p className="muted">
              {row.designation} Dataset {row.dataset_id} · {row.calculation_version}
            </p>
            <section className="panel">
              <h2>Financial measures and basis</h2>
              <dl className="intelligence-metrics">
                {Object.entries(row.metrics || {}).map(([key, value]) => (
                  <div key={key}>
                    <dt>{key.replaceAll('_', ' ')}</dt>
                    <dd>{display(key, value)}</dd>
                  </div>
                ))}
              </dl>
              {[
                'basis',
                'notice',
                'interpretation',
                'unavailable_reason',
                'ageing_basis',
                'status',
                'data_completeness',
              ]
                .filter((key) => row[key])
                .map((key) => (
                  <p key={key}>{display(key, row[key])}</p>
                ))}
              {[
                'missing',
                'unavailable',
                'unverified_checks',
                'unsupported_fields',
                'missing_metrics',
              ]
                .filter((key) => row[key]?.length)
                .map((key) => (
                  <p key={key}>Unavailable / unverified: {display(key, row[key])}</p>
                ))}
            </section>
            {['risk', 'reconciliation'].includes(module) && (
              <FinancialActions module={module} query={query} row={row} onRefresh={state.retry} />
            )}
            {row.ageing && (
              <section className="panel">
                <h2>Outstanding payment ageing</h2>
                <DataTable
                  label="Outstanding ageing buckets"
                  rows={Object.entries(row.ageing).map(([bucket, values]) => ({
                    bucket,
                    ...values,
                  }))}
                  rowKey={(item) => item.bucket}
                  columns={[
                    { key: 'bucket', label: 'Contractual due-date bucket' },
                    { key: 'invoices', label: 'Invoices with a remaining balance' },
                    {
                      key: 'outstanding_paise',
                      label: 'Outstanding balance',
                      render: (item) => formatMoney(item.outstanding_paise),
                    },
                  ]}
                />
              </section>
            )}
            {row.ranking && (
              <section className="panel">
                <h2>Expenditure drill-down</h2>
                <DataTable
                  label="Expenditure ranking"
                  rows={row.ranking}
                  rowKey={(item) => String(item._id)}
                  columns={[
                    {
                      key: '_id',
                      label: 'Group',
                      render: (item) => (
                        <button
                          className="button subtle"
                          disabled={item._id == null}
                          onClick={() => drillDown(item._id)}
                        >
                          {item.name || item._id || 'Unspecified source'}
                        </button>
                      ),
                    },
                    {
                      key: 'amount_paise',
                      label: 'Net external cash',
                      render: (item) => formatMoney(item.amount_paise),
                    },
                    { key: 'records', label: 'Records' },
                  ]}
                />
              </section>
            )}
            {row.edges && (
              <section className="panel">
                <h2>Stored financial relationships</h2>
                {row.edges.map((edge) => (
                  <details key={edge.id || `${edge.source}-${edge.destination}`}>
                    <summary>
                      {edge.source || 'Unknown source'} →{' '}
                      {edge.destination || 'Unknown destination'} ·{' '}
                      {formatMoney(edge.amount_paise ?? edge.value_paise ?? 0)}
                    </summary>
                    <p>
                      {edge.category || edge.relationship} · {edge.effective_from || edge.date}
                    </p>
                    <Link
                      to={`/government/${edge.evidence_kind || 'contracts'}/${edge.evidence_id}`}
                    >
                      Open stored evidence
                    </Link>
                  </details>
                ))}
              </section>
            )}
            {row.internal_edges?.length > 0 && (
              <section className="panel">
                <h2>Internal fund releases</h2>
                <p>
                  These transfers are separate from external expenditure and are not added to its
                  total.
                </p>
                {row.internal_edges.map((edge) => (
                  <details key={edge.id || `${edge.source}-${edge.destination}`}>
                    <summary>
                      {edge.source} → {edge.destination} · {formatMoney(edge.amount_paise)}
                    </summary>
                    <Link to={`/government/${edge.evidence_kind || 'funds'}/${edge.evidence_id}`}>
                      Open stored release
                    </Link>
                  </details>
                ))}
              </section>
            )}
            {module === 'risk' && (
              <section className="panel">
                <h2>Risk evidence coverage</h2>
                <p>
                  {row.indicators?.length
                    ? `${row.indicators.length} configured review thresholds were exceeded.`
                    : 'No available signal exceeded its configured review threshold. Missing evidence still prevents an overall assessment.'}
                </p>
                <p>Available dimensions: {row.available_dimensions?.join(', ') || 'None'}.</p>
                {row.indicators?.map((indicator) => (
                  <article key={indicator.indicator}>
                    <h3>{indicator.indicator.replaceAll('_', ' ')}</h3>
                    <p>{indicator.explanation}</p>
                    <Link
                      to={
                        indicator.dimension === 'compliance_history'
                          ? `/contractors/${params.get('contractor_id')}?${query}`
                          : `/intelligence/${indicator.dimension === 'agency_concentration' ? 'procurement' : 'payments'}?${query}`
                      }
                    >
                      Inspect supporting evidence
                    </Link>
                  </article>
                ))}
                <Link to={`/intelligence/payments?${query}`}>Inspect payment evidence</Link>
                {' · '}
                <Link to={`/intelligence/procurement?${query}`}>Inspect procurement evidence</Link>
              </section>
            )}
            <section className="panel">
              <h2>Supporting records</h2>
              <p>
                Summary metrics cover the full selected scope. This table and CSV evidence section
                are bounded to the current page.
              </p>
              <DataTable
                label="Intelligence evidence"
                rows={records}
                rowKey={(item) => item.id || item._id || item.source_id || item.indicator}
                columns={columns.map((key) => ({
                  key,
                  label: key === '_net_paise' ? 'Net cash effect' : key.replaceAll('_', ' '),
                  render: (item) =>
                    key === 'id' && sourceKinds[module] ? (
                      <>
                        <Link to={`/government/${sourceKinds[module]}/${item.id}`}>{item.id}</Link>
                        {sourceKinds[module] === 'transactions' && (
                          <Link
                            className="button subtle"
                            to={`/intelligence/document-chain/${item.id}?${query}`}
                          >
                            Document chain
                          </Link>
                        )}
                      </>
                    ) : references[key] && item[key] ? (
                      <Link
                        to={`${['contractors', 'agencies', 'departments', 'projects'].includes(references[key]) ? '' : '/government'}/${references[key]}/${item[key]}?${query}`}
                      >
                        {item[key]}
                      </Link>
                    ) : (
                      display(key, item[key])
                    ),
                }))}
              />
              {row.next_cursor && (
                <button className="button" onClick={() => change('after', row.next_cursor)}>
                  Next evidence page
                </button>
              )}
            </section>
          </>
        )}
      </AsyncState>
    </>
  );
}
