import { useCallback } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AsyncState } from './AsyncState';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import { formatMoney } from '../lib';

function StateEvidence({ record }) {
  if (!record) return 'No published evidence';
  function value(key, item) {
    if (item == null) return 'Not recorded';
    if (key.endsWith('_paise')) return formatMoney(item);
    if (key === 'owners')
      return item.map((owner) => (
        <p key={owner.person_id}>
          <Link to={`/government/persons/${owner.person_id}`}>{owner.person_id}</Link>
          {' · '}
          {owner.basis_points / 100}% ownership
        </p>
      ));
    if (Array.isArray(item)) return item.join(', ');
    if (key === 'source_financial_statement_id')
      return <Link to={`/government/financials/${item}`}>{item}</Link>;
    return String(item).replaceAll('_', ' ');
  }
  return (
    <dl className="lifecycle-evidence">
      {Object.entries(record.payload).map(([key, item]) => (
        <div key={key}>
          <dt>{key.replaceAll('_', ' ').replace('paise', '(INR)')}</dt>
          <dd>{value(key, item)}</dd>
        </div>
      ))}
    </dl>
  );
}

export function LifecyclePanel({ identity, asOf, knownAsOf }) {
  const [params, setParams] = useSearchParams();
  const compareTo = params.get('compare_to') || '';
  const load = useCallback(
    (signal) =>
      api.get(
        `/api/v1/governance/contractors/${identity}/lifecycle?${new URLSearchParams({
          ...(asOf && { as_of: asOf }),
          ...(knownAsOf && { known_as_of: knownAsOf }),
          ...(compareTo && { compare_to: compareTo }),
        })}`,
        { signal },
      ),
    [identity, asOf, knownAsOf, compareTo],
  );
  const state = useApi(load, [identity, asOf, knownAsOf, compareTo]);
  return (
    <details className="panel">
      <summary>Historical business state and comparison</summary>
      <label>
        Compare with date
        <input
          type="date"
          value={compareTo}
          onChange={(event) => {
            const next = new URLSearchParams(params);
            if (event.target.value) next.set('compare_to', event.target.value);
            else next.delete('compare_to');
            setParams(next);
          }}
        />
      </label>
      <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
        <p>{state.data?.policy_note}</p>
        {state.data?.current?.reasons.map((reason) => (
          <p key={reason}>{reason}</p>
        ))}
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Business evidence</th>
                <th>Selected date</th>
                {compareTo && <th>Comparison date</th>}
              </tr>
            </thead>
            <tbody>
              {Object.entries(state.data?.current?.states || {}).map(([key, value]) => (
                <tr key={key}>
                  <th scope="row">
                    {key.replaceAll('_', ' ')}
                    {state.data.changed_sections.includes(key) ? ' · Changed' : ''}
                  </th>
                  <td>
                    <StateEvidence record={value} />
                  </td>
                  {compareTo && (
                    <td>
                      <StateEvidence record={state.data.comparison?.states[key]} />
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </AsyncState>
    </details>
  );
}
