import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { formatMoney } from '../lib';

export default function GovernmentOverview() {
  const { user } = useAuth();
  const [state, setState] = useState('');
  const [message, setMessage] = useState('');
  const load = useCallback(
    (signal) =>
      api
        .get('/api/v1/ecosystem/dashboard/summary?' + new URLSearchParams({ state_id: state }), {
          signal,
        })
        .catch((error) => {
          if (error.status === 404) return null;
          throw error;
        }),
    [state],
  );
  const data = useApi(load, [state]);
  const fetchOptions = useCallback(
    (signal) => api.get('/api/v1/ecosystem/selection/options', { signal }),
    [],
  );
  const options = useApi(fetchOptions, []);
  async function select(id) {
    try {
      await api.post(`/api/v1/ecosystem/selection/${encodeURIComponent(id)}`, {});
      window.history.replaceState(null, '', window.location.pathname);
      window.location.reload();
    } catch (error) {
      setMessage(error.message);
    }
  }
  return (
    <section className="panel">
      <h2>Active dataset</h2>
      <Link className="button subtle" to="/intelligence/expenditure">
        Open financial intelligence
      </Link>
      {Array.isArray(options.data?.items) && (
        <label>
          Dataset
          <select
            aria-label="Active dataset"
            value={options.data.active_dataset_id || ''}
            disabled={user?.role !== 'admin'}
            onChange={(event) => select(event.target.value)}
          >
            {options.data.items.map((row) => (
              <option key={row.dataset_id} value={row.dataset_id}>
                {row.filename} · {row.dataset_id}
              </option>
            ))}
          </select>
        </label>
      )}
      {message && <p role="alert">{message}</p>}
      {data.data?.metrics && Array.isArray(data.data?.regions) && (
        <>
          <p>
            Synthetic demonstration · Cutoff {data.data.cutoff} · Dataset {data.data.dataset_id}
          </p>
          <div className="metric-grid">
            {Object.entries(data.data.metrics).map(([key, value]) => (
              <article className="metric-card" key={key}>
                <span>{key.replaceAll('_', ' ')}</span>
                <strong>
                  {key.endsWith('_paise') ? formatMoney(value) : value.toLocaleString('en-IN')}
                </strong>
              </article>
            ))}
          </div>
          <label>
            Expenditure region
            <select value={state} onChange={(event) => setState(event.target.value)}>
              <option value="">All regions</option>
              {data.data.regions.map((row) => (
                <option key={row._id} value={row._id}>
                  {row.name}
                </option>
              ))}
            </select>
          </label>
          <h3>Geographic expenditure</h3>
          <ul>
            {data.data.regions.map((row) => (
              <li key={row._id}>
                <Link to={`/government/projects?state_id=${encodeURIComponent(row._id || '')}`}>
                  {row.name}
                </Link>{' '}
                <Link to={`/government/geography?state_id=${encodeURIComponent(row._id || '')}`}>
                  Districts and places
                </Link>{' '}
                · {formatMoney(row.amount_paise)} · {row.transactions} payments
              </li>
            ))}
          </ul>
          <Link className="button" to="/government/contractors">
            Contractor intelligence
          </Link>
        </>
      )}
      {data.error && <p role="alert">{data.error.message}</p>}
    </section>
  );
}
