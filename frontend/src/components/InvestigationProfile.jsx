import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import { formatMoney } from '../lib';
import { AsyncState } from './AsyncState';
import { DataTable } from './DataTable';

export function InvestigationProfile({ kind, identity }) {
  const key = {
    contractors: 'contractor',
    projects: 'project',
    agencies: 'agency',
    departments: 'department_id',
  }[kind];
  const load = useCallback(
    (signal) =>
      api.get(`/api/v1/investigations?${new URLSearchParams({ [key]: identity })}`, { signal }),
    [key, identity],
  );
  const state = useApi(load, [kind, identity]);
  return (
    <section className="panel">
      <h2>Related investigations and recorded recoveries</h2>
      <p>
        Only cases permitted by your dataset, department and case grants appear. A case is not a
        finding of misconduct.
      </p>
      <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
        {state.data && (
          <>
            <p>
              {state.data.summary.open_cases} open · {state.data.summary.closed_cases} closed.
              Verified recoveries: {formatMoney(state.data.summary.recovered_paise)}.
            </p>
            <DataTable
              label="Entity investigation cases"
              rows={state.data.items}
              rowKey={(row) => row.id}
              columns={[
                {
                  key: 'title',
                  label: 'Case',
                  render: (row) => <Link to={`/investigations/${row.id}`}>{row.title}</Link>,
                },
                { key: 'status', label: 'Status' },
                { key: 'review_status', label: 'Review status' },
              ]}
            />
            {!state.data.items.length && (
              <p>No accessible investigation cases are linked to this entity.</p>
            )}
            <Link
              className="button subtle"
              to={`/investigations?${new URLSearchParams({ [key]: identity })}`}
            >
              View related case register and financial exposure
            </Link>
          </>
        )}
      </AsyncState>
    </section>
  );
}
