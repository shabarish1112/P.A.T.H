import { useCallback } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AsyncState } from './AsyncState';
import { DataTable } from './DataTable';
import { PageHeader } from './PageHeader';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import { formatMoney } from '../lib';

export function FinancialLedger() {
  const [params, setParams] = useSearchParams();
  const query = params.toString();
  const load = useCallback(
    (signal) => api.get(`/api/v1/intelligence/expenditure?${query}`, { signal }),
    [query],
  );
  const state = useApi(load, [query]);
  return (
    <>
      <PageHeader
        title="Master Transactions"
        eyebrow="Shared financial scope"
        description="The ledger uses the same net external-cash definition and filters as financial intelligence."
        actions={
          <Link className="button subtle" to={`/intelligence/expenditure?${query}`}>
            Edit analytical filters
          </Link>
        }
      />
      <section className="panel">
        <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
          {state.data && (
            <>
              <p>
                Dataset {state.data.dataset_id} · {state.data.metrics.eligible_transactions}{' '}
                eligible records
              </p>
              <p>
                Scoped net external cash:{' '}
                <strong>{formatMoney(state.data.metrics.net_disbursements_paise)}</strong>
              </p>
              <DataTable
                label="Scoped transaction ledger"
                rows={state.data.items}
                rowKey={(row) => row.id}
                columns={[
                  {
                    key: 'id',
                    label: 'Transaction',
                    render: (row) => <Link to={`/investigation/${row.id}?${query}`}>{row.id}</Link>,
                  },
                  { key: 'effective_from', label: 'Payment date' },
                  { key: 'agency_id', label: 'Agency reference' },
                  { key: 'contractor_id', label: 'Contractor reference' },
                  { key: 'project_id', label: 'Project reference' },
                  {
                    key: '_net_paise',
                    label: 'Net cash effect',
                    render: (row) => formatMoney(row._net_paise),
                  },
                ]}
              />
              {state.data.next_cursor && (
                <button
                  className="button subtle"
                  onClick={() => {
                    const next = new URLSearchParams(params);
                    next.set('after', state.data.next_cursor);
                    setParams(next);
                  }}
                >
                  Next scoped records
                </button>
              )}
            </>
          )}
        </AsyncState>
      </section>
    </>
  );
}
