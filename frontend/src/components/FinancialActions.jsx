import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';

export function FinancialActions({ module, query, row, onRefresh }) {
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [message, setMessage] = useState('');
  const [exceptions, setExceptions] = useState([]);
  if (!['admin', 'reviewer'].includes(user?.role)) return null;
  async function perform(action) {
    setBusy(true);
    setError(null);
    setMessage('');
    try {
      await action();
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  async function publish() {
    await perform(async () => {
      const path = module === 'risk' ? 'risk/assess' : 'reconciliation/scan';
      const result = await api.post(`/api/v1/intelligence/${path}?${query}`, {});
      if (module === 'risk') setMessage(`Recorded assessment ${result.id}. ${result.status}.`);
      else {
        setExceptions(result.items);
        setMessage(
          `Recorded ${result.exception_count} exceptions. Source ledgers were not changed.`,
        );
      }
    });
  }
  async function rules(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    await perform(async () => {
      await api.post('/api/v1/intelligence/risk/rules', {
        version: values.version,
        effective_from: values.effective_from,
        expected_revision: row.rule_revision || 0,
        unpaid_share: Number(values.unpaid_share),
        top_one_share: Number(values.top_one_share),
        weights: Object.fromEntries(
          Object.keys(row.research_dimension_weights).map((key) => [key, Number(values[key])]),
        ),
      });
      setMessage('Saved a new immutable research rule version.');
      onRefresh();
    });
  }
  async function review(event, item) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    await perform(async () => {
      const result = await api.post(`/api/v1/intelligence/reconciliation/${item.id}/review`, {
        expected_revision: item.revision,
        status: values.status,
        note: values.note,
      });
      setExceptions((items) =>
        items.map((previous) => (previous.id === item.id ? { ...previous, ...result } : previous)),
      );
      setMessage('Recorded a new review revision.');
    });
  }
  return (
    <section className="panel">
      <h2>Authorized review actions</h2>
      <button className="button" disabled={busy} onClick={publish}>
        {busy
          ? 'Recording…'
          : module === 'risk'
            ? 'Save evidence-backed assessment'
            : 'Publish reconciliation exceptions'}
      </button>
      {message && <p role="status">{message}</p>}
      {error && <p role="alert">{error.message}</p>}
      {module === 'risk' && user.role === 'admin' && (
        <details>
          <summary>Version research thresholds and weights</summary>
          <p>
            These are research assumptions. Missing dimensions keep the overall assessment
            unavailable; they do not imply low risk.
          </p>
          <form className="intelligence-filters" onSubmit={rules}>
            <label>
              New rule version
              <input name="version" required maxLength={100} />
            </label>
            <label>
              Effective date
              <input name="effective_from" type="date" required />
            </label>
            <label>
              Unpaid claim share threshold
              <input
                name="unpaid_share"
                type="number"
                min="0"
                max="1"
                step="0.01"
                defaultValue="0.25"
                required
              />
            </label>
            <label>
              Top contractor award share threshold
              <input
                name="top_one_share"
                type="number"
                min="0"
                max="1"
                step="0.01"
                defaultValue="0.5"
                required
              />
            </label>
            {Object.entries(row.research_dimension_weights || {}).map(([key, value]) => (
              <label key={key}>
                {key.replaceAll('_', ' ')} weight (%)
                <input
                  type="number"
                  name={key}
                  min="0"
                  max="100"
                  step="1"
                  defaultValue={value}
                  required
                />
              </label>
            ))}
            <button className="button" disabled={busy}>
              Save research rule version
            </button>
          </form>
        </details>
      )}
      {exceptions.map((item) => (
        <details key={item.id}>
          <summary>
            {item.category}: {item.source_id} · {item.status}
          </summary>
          <Link
            className="button subtle"
            to={`/investigations?${new URLSearchParams({ source_kind: 'exceptions', source_id: item.id })}`}
          >
            Prepare investigation referral
          </Link>
          <form className="governance-form" onSubmit={(event) => review(event, item)}>
            <label>
              Review status
              <select name="status">
                <option value="under_review">Under review</option>
                <option value="resolved">Resolved</option>
                <option value="accepted_limitation">Accepted limitation</option>
              </select>
            </label>
            <label>
              Review evidence and reason
              <textarea name="note" minLength={10} maxLength={2000} required />
            </label>
            <button className="button" disabled={busy}>
              Record review revision
            </button>
          </form>
        </details>
      ))}
    </section>
  );
}
