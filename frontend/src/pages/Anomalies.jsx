import { PageHeader } from '../components/PageHeader';
import { Link, useSearchParams } from 'react-router-dom';

import { AsyncState } from '../components/AsyncState';
import { DataTable } from '../components/DataTable';
import { RiskBadge } from '../components/RiskBadge';
import { RISK_LEVELS } from '../constants';
import { useAnomalies } from '../hooks/data';
import { formatMoney } from '../lib';

export default function Anomalies() {
  const [searchParams, setSearchParams] = useSearchParams();
  const risk = RISK_LEVELS.includes(searchParams.get('risk')) ? searchParams.get('risk') : '';
  function setRisk(value) {
    setSearchParams(value ? { risk: value } : {});
  }
  const limit = 50;
  const requestedPage = Number(searchParams.get('page') || 1);
  const page =
    Number.isInteger(requestedPage) && requestedPage >= 1 && requestedPage <= 100
      ? requestedPage
      : 1;
  const offset = (page - 1) * limit;
  const state = useAnomalies({ risk, limit, offset });
  const total = state.data?.total ?? state.data?.items?.length ?? 0;
  function goToPage(next) {
    const params = new URLSearchParams(searchParams);
    if (next === 1) params.delete('page');
    else params.set('page', String(next));
    setSearchParams(params);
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
          to={`/investigation/${encodeURIComponent(row.transaction_id)}`}
        >
          {row.transaction_id}
        </Link>
      ),
    },
    { key: 'agency', label: 'Agency' },
    { key: 'vendor', label: 'Vendor' },
    {
      key: 'amount',
      align: 'right',
      label: 'Amount',
      render: (row) => formatMoney(row.amount_paise),
    },
    { key: 'score', align: 'right', label: 'Score', render: (row) => row.score.toFixed(4) },
    { key: 'risk', label: 'Risk', render: (row) => <RiskBadge risk={row.risk} /> },
  ];
  return (
    <>
      <PageHeader
        title="Anomaly Explorer"
        description="Only the configured Top-K cases from the active model run are shown."
        eyebrow="Ranked screening output"
      />
      <section className="panel">
        <Link className="button subtle" to="/forensics/alerts">
          Open persisted forensic alerts and human validation
        </Link>
        <div className="toolbar">
          <label>
            Risk
            <select
              aria-label="Risk"
              value={risk}
              onChange={(event) => setRisk(event.target.value)}
            >
              <option value="">All</option>
              {RISK_LEVELS.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
        </div>
        {!state.loading && state.data && (
          <p className="muted">{total.toLocaleString()} payments match</p>
        )}
        <AsyncState
          loading={state.loading}
          error={state.error}
          empty={!state.data?.items?.length}
          emptyMessage={
            risk
              ? 'No transactions match this risk filter.'
              : 'No anomaly screening results are available yet.'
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
            <span aria-live="polite">Page {page}</span>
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
