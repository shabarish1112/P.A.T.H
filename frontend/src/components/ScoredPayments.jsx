import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import { formatMoney } from '../lib';
import { AsyncState } from './AsyncState';
import { DataTable } from './DataTable';

export default function ScoredPayments() {
  const [offset, setOffset] = useState(0);
  const [reviewOnly, setReviewOnly] = useState(true);
  const state = useApi(
    (signal) =>
      api.get(`/api/models/supervised/payments?offset=${offset}&review_only=${reviewOnly}`, {
        signal,
      }),
    [offset, reviewOnly],
  );
  return (
    <section className="panel">
      <h2>Supervised payment results</h2>
      <p>
        Scores identify patterns learned from synthetic labels, not verified fraud probabilities.
        Train and validation payments were used in model development; only test metrics measure
        held-out performance.
      </p>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={reviewOnly}
          onChange={(event) => {
            setReviewOnly(event.target.checked);
            setOffset(0);
          }}
        />{' '}
        Show payments recommended for review only
      </label>
      <AsyncState
        loading={state.loading}
        error={state.error}
        empty={!state.data?.items?.length}
        emptyMessage="No scored payments match this view. Import a complete pack to generate scores."
        onRetry={state.retry}
      >
        <DataTable
          label="Supervised payment results"
          rows={state.data?.items || []}
          rowKey={(row) => row.transaction_id}
          columns={[
            {
              key: 'transaction_id',
              label: 'Payment',
              render: (row) => (
                <Link
                  className="record-link"
                  to={`/investigation/${encodeURIComponent(row.transaction_id)}`}
                >
                  {row.transaction_id}
                </Link>
              ),
            },
            {
              key: 'vendor',
              label: 'Vendor',
              render: (row) => (
                <Link
                  className="record-link"
                  to={`/profiles/vendors?${new URLSearchParams({ name: row.vendor })}`}
                >
                  {row.vendor}
                </Link>
              ),
            },
            { key: 'agency', label: 'Agency' },
            {
              key: 'amount_paise',
              label: 'Amount',
              render: (row) => formatMoney(row.amount_paise),
            },
            {
              key: 'score',
              label: 'Synthetic pattern score',
              render: (row) => `${(row.supervised_prediction.score * 100).toFixed(1)} / 100`,
            },
            {
              key: 'split',
              label: 'Evaluation group',
              render: (row) =>
                row.supervised_prediction.split === 'test'
                  ? 'Held-out test'
                  : `${row.supervised_prediction.split} (development)`,
            },
          ]}
        />
      </AsyncState>
      <div className="pagination-actions">
        <button
          type="button"
          className="button subtle"
          disabled={state.loading || offset === 0}
          onClick={() => setOffset(Math.max(0, offset - 25))}
        >
          Previous scores
        </button>
        <span>{state.data?.total || 0} matching payments</span>
        <button
          type="button"
          className="button subtle"
          disabled={state.loading || offset + 25 >= (state.data?.total || 0)}
          onClick={() => setOffset(offset + 25)}
        >
          Next scores
        </button>
      </div>
    </section>
  );
}
