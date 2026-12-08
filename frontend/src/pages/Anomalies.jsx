import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { PageHeader } from '../components/PageHeader';
import { AsyncState } from '../components/AsyncState';
import { DataTable } from '../components/DataTable';
import { RiskBadge } from '../components/RiskBadge';
import { RISK_LEVELS, REVIEW_STATUSES } from '../constants';
import { useAnomalies } from '../hooks/data';
import { formatMoney, formatPaymentDate } from '../lib';
import { api } from '../services/api';

const FILTERS = [
  'q',
  'risk',
  'model',
  'run_id',
  'review_status',
  'vendor',
  'agency',
  'scheme',
  'district',
  'date_from',
  'date_to',
  'min_amount',
  'max_amount',
  'sort',
  'order',
];

export default function Anomalies() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState('');
  const limit = [25, 50, 100].includes(Number(searchParams.get('limit')))
    ? Number(searchParams.get('limit'))
    : 50;
  const requested = Number(searchParams.get('page') || 1);
  const page =
    Number.isInteger(requested) && requested > 0 && requested <= Math.ceil(5000 / limit)
      ? requested
      : 1;
  const offset = (page - 1) * limit;
  const filters = Object.fromEntries(
    FILTERS.filter((key) => searchParams.get(key)).map((key) => [key, searchParams.get(key)]),
  );
  const state = useAnomalies({ ...filters, limit, offset });
  const total = state.data?.total ?? state.data?.items?.length ?? 0;
  function apply(event) {
    event.preventDefault();
    const next = new URLSearchParams();
    for (const [key, value] of new FormData(event.currentTarget)) {
      if (String(value).trim()) next.set(key, String(value).trim());
    }
    setSearchParams(next);
  }
  function goToPage(next) {
    const params = new URLSearchParams(searchParams);
    if (next === 1) params.delete('page');
    else params.set('page', String(next));
    setSearchParams(params);
  }
  async function download() {
    setExporting(true);
    setExportError('');
    try {
      const params = new URLSearchParams({ ...filters, limit: '5000' });
      const content = await api.get(`/api/anomalies/export?${params}`);
      const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = 'path-screening-observations.csv';
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      setExportError(error.message || 'Export failed. Retry when the connection is available.');
    } finally {
      setExporting(false);
    }
  }
  const columns = [
    { key: 'rank', align: 'right', label: 'Rank' },
    {
      key: 'transaction_id',
      label: 'Transaction',
      render: (row) => (
        <Link
          className="record-link"
          state={{ fromQueue: searchParams.toString() }}
          to={`/investigation/${encodeURIComponent(row.transaction_id)}${row.run_id || state.data?.selected_run_id ? '?' + new URLSearchParams({ run_id: row.run_id || state.data.selected_run_id }) : ''}`}
        >
          {row.transaction_id}
        </Link>
      ),
    },
    { key: 'agency', label: 'Agency' },
    { key: 'vendor', label: 'Vendor / contractor' },
    {
      key: 'amount',
      align: 'right',
      label: 'Amount',
      render: (row) => formatMoney(row.amount_paise),
    },
    { key: 'score', align: 'right', label: 'Raw score', render: (row) => row.score.toFixed(4) },
    {
      key: 'rank_percentile',
      align: 'right',
      label: 'Rank percentile',
      render: (row) =>
        typeof row.rank_percentile === 'number'
          ? `${row.rank_percentile.toFixed(2)}%`
          : 'Unavailable',
    },
    { key: 'risk', label: 'Risk', render: (row) => <RiskBadge risk={row.risk} /> },
    {
      key: 'review_status',
      label: 'Payment review',
      render: (row) => row.review_status || 'Unreviewed',
    },
    {
      key: 'date',
      label: 'Payment date',
      render: (row) => (row.date ? formatPaymentDate(row.date) : 'Unavailable'),
    },
    { key: 'district', label: 'District' },
  ];
  return (
    <>
      <PageHeader
        title="Anomaly Explorer"
        eyebrow="Ranked screening output"
        description="Screening observations from one published model version. Scores and percentiles are not fraud probabilities."
      />
      <section className="panel anomaly-filters">
        <div className="summary-actions">
          <Link className="button subtle" to="/forensics/alerts">
            Forensic research alerts
          </Link>
          <Link className="button subtle" to="/intelligence/reconciliation">
            Accounting reconciliation
          </Link>
          <Link className="button subtle" to="/investigations">
            Evidence-backed case findings
          </Link>
        </div>
        <form key={searchParams.toString()} onSubmit={apply} aria-label="Anomaly filters">
          <div className="control-grid">
            <label>
              Search
              <input
                name="q"
                defaultValue={filters.q || ''}
                maxLength={160}
                placeholder="Payment, contractor or agency"
              />
            </label>
            <label>
              Risk
              <select aria-label="Risk" name="risk" defaultValue={filters.risk || ''}>
                <option value="">All</option>
                {RISK_LEVELS.map((risk) => (
                  <option key={risk}>{risk}</option>
                ))}
              </select>
            </label>
            <label>
              Model
              <select
                name="model"
                defaultValue={filters.model || ''}
                onChange={(event) => {
                  event.currentTarget.form.elements.run_id.value = '';
                }}
              >
                <option value="">Active model</option>
                <option value="if">IF</option>
                <option value="eif">EIF-lite</option>
                <option value="dif">DIF-lite</option>
              </select>
            </label>
            <label>
              Model version
              <select name="run_id" defaultValue={filters.run_id || ''}>
                <option value="">Latest selected model</option>
                {(state.data?.available_runs || []).map((run) => (
                  <option key={run.run_id} value={run.run_id}>
                    {run.label} · {run.run_id.slice(0, 10)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Payment review
              <select name="review_status" defaultValue={filters.review_status || ''}>
                <option value="">All review states</option>
                <option>Unreviewed</option>
                {REVIEW_STATUSES.map((status) => (
                  <option key={status}>{status}</option>
                ))}
              </select>
            </label>
            <label>
              Sort by
              <select name="sort" defaultValue={filters.sort || 'rank'}>
                <option value="rank">Rank</option>
                <option value="score">Raw score</option>
                <option value="amount">Amount</option>
                <option value="risk">Severity</option>
                <option value="date">Date</option>
                <option value="transaction_id">Transaction ID</option>
              </select>
            </label>
            <label>
              Order
              <select name="order" defaultValue={filters.order || 'asc'}>
                <option value="asc">Ascending</option>
                <option value="desc">Descending</option>
              </select>
            </label>
            <label>
              Rows per page
              <select name="limit" defaultValue={limit}>
                {[25, 50, 100].map((size) => (
                  <option key={size}>{size}</option>
                ))}
              </select>
            </label>
          </div>
          <details className="filter-advanced">
            <summary>Dates, amounts and geography</summary>
            <div className="control-grid">
              {['vendor', 'agency', 'scheme', 'district'].map((key) => (
                <label key={key}>
                  {key === 'vendor'
                    ? 'Vendor / contractor name'
                    : key[0].toUpperCase() + key.slice(1)}
                  <input
                    name={key}
                    maxLength={key === 'agency' || key === 'district' ? 120 : 160}
                    defaultValue={filters[key] || ''}
                  />
                </label>
              ))}
              <label>
                From date
                <input type="date" name="date_from" defaultValue={filters.date_from || ''} />
              </label>
              <label>
                To date
                <input type="date" name="date_to" defaultValue={filters.date_to || ''} />
              </label>
              <label>
                Minimum amount (INR)
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  name="min_amount"
                  defaultValue={filters.min_amount || ''}
                />
              </label>
              <label>
                Maximum amount (INR)
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  name="max_amount"
                  defaultValue={filters.max_amount || ''}
                />
              </label>
            </div>
          </details>
          <div className="summary-actions">
            <button className="button primary" type="submit">
              Apply filters
            </button>
            <button className="button subtle" type="button" onClick={() => setSearchParams({})}>
              Reset filters
            </button>
            <button
              className="button subtle"
              type="button"
              disabled={exporting || state.loading || !!state.error || total === 0}
              onClick={download}
            >
              {exporting ? 'Exporting…' : 'Export matching CSV'}
            </button>
          </div>
        </form>
        {exportError && <p role="alert">{exportError}</p>}
        {!state.loading && !state.error && state.data && (
          <div className="source-provenance">
            <p className="muted" aria-live="polite">
              {total.toLocaleString()} {total === 1 ? 'payment matches' : 'payments match'} ·{' '}
              {state.data.selected_model_label || 'No completed model'} · configured review capacity{' '}
              {state.data.review_capacity ?? 'unavailable'}.
            </p>
            <details>
              <summary>Dataset and model provenance</summary>
              <p>
                Dataset:{' '}
                <span className="identifier">{state.data.dataset_id || 'Unavailable'}</span>
              </p>
              <p>
                Model version:{' '}
                <span className="identifier">{state.data.selected_run_id || 'Unavailable'}</span>
              </p>
              <p>
                Scored:{' '}
                {state.data.scored_at
                  ? new Date(state.data.scored_at).toLocaleString('en-IN')
                  : 'Unavailable'}{' '}
                · source transactions:{' '}
                {state.data.source_transactions?.toLocaleString() ?? 'Unavailable'}
              </p>
              <p>
                Percentile describes position in this run, not likelihood of wrongdoing. Payment
                review labels are distinct from independently approved case findings. Only Top-K
                screening results are shown.
              </p>
            </details>
            {!!state.data.duplicate_alerts_suppressed && (
              <p role="status">
                {state.data.duplicate_alerts_suppressed} duplicate stored alerts excluded from this
                view.
              </p>
            )}
          </div>
        )}
        <AsyncState
          loading={state.loading}
          error={state.error}
          empty={!state.data?.items?.length}
          emptyMessage={
            Object.keys(filters).length
              ? 'No transactions match these filters. Adjust or reset the filters.'
              : 'No published IF, EIF-lite or DIF-lite screening exists for this dataset. Open Forensic research alerts above for historical results, or queue supported local analysis in ML Control.'
          }
          onRetry={state.retry}
        >
          <DataTable
            label="Ranked anomaly results"
            columns={columns}
            rows={state.data?.items || []}
            rowKey={(row) => row.id}
          />
        </AsyncState>
        {!state.loading && !state.error && (page > 1 || total > limit) && (
          <nav className="pagination-actions summary-actions" aria-label="Review queue pages">
            <button
              type="button"
              className="button subtle"
              disabled={page === 1}
              onClick={() => goToPage(page - 1)}
            >
              Previous
            </button>
            <span aria-live="polite">
              Page {page} of {Math.max(1, Math.ceil(total / limit))}
            </span>
            <button
              type="button"
              className="button subtle"
              disabled={offset + limit >= total}
              onClick={() => goToPage(page + 1)}
            >
              Next
            </button>
          </nav>
        )}
      </section>
    </>
  );
}
