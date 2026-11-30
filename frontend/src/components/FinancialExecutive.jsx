import { useCallback, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AsyncState } from './AsyncState';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import { formatMoney } from '../lib';

const measures = [
  ['budget_allocation_paise', 'Recorded budget allocations', 'budgets'],
  ['fund_release_paise', 'Funds released internally', 'budgets'],
  ['awarded_contract_paise', 'Approved contract awards', 'procurement'],
  ['certified_work_paise', 'Work certified', 'payments'],
  ['actual_external_cash_paise', 'Net external payments', 'expenditure'],
  ['outstanding_certified_paise', 'Outstanding certified claims', 'payments'],
  ['unspent_released_paise', 'Released funds less net cash paid', 'budgets'],
];
export function FinancialExecutive() {
  const [open, setOpen] = useState(false);
  const [params] = useSearchParams();
  const query = params.toString();
  const load = useCallback(
    (signal) =>
      open ? api.get(`/api/v1/intelligence/executive?${query}`, { signal }) : Promise.resolve(null),
    [open, query],
  );
  const state = useApi(load, [open, query]);
  return (
    <details className="panel" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Financial intelligence overview</summary>
      <AsyncState loading={open && state.loading} error={state.error} onRetry={state.retry}>
        {state.data && (
          <>
            <p>{state.data.basis}</p>
            <p>{state.data.notice}</p>
            <div className="metric-grid">
              {measures.map(([key, label, module]) => (
                <article className="metric-card" key={key}>
                  <span>{label}</span>
                  <strong>
                    {state.data.metrics[key] == null
                      ? 'Unavailable'
                      : formatMoney(state.data.metrics[key])}
                  </strong>
                  <Link className="button subtle" to={`/intelligence/${module}?${query}`}>
                    Inspect supporting records
                  </Link>
                </article>
              ))}
            </div>
          </>
        )}
      </AsyncState>
      <Link className="button subtle" to={`/intelligence/expenditure?${query}`}>
        Open financial workspace
      </Link>
    </details>
  );
}
