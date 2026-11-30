import { useCallback, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { AsyncState } from '../components/AsyncState';
import { PageHeader } from '../components/PageHeader';
import { useAuth } from '../contexts/AuthContext';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';

export default function FinancialDocuments() {
  const { transactionId } = useParams();
  const [params] = useSearchParams();
  const { user } = useAuth();
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);
  const query = params.toString();
  const load = useCallback(
    (signal) =>
      api.get(`/api/v1/intelligence/document-chain/${transactionId}?${query}`, { signal }),
    [transactionId, query],
  );
  const state = useApi(load, [transactionId, query]);
  const dates = new URLSearchParams(
    [...params].filter(([key]) => ['as_of', 'known_as_of'].includes(key)),
  );
  async function prepare() {
    setSaving(true);
    setError(null);
    try {
      await api.post(`/api/v1/intelligence/document-chain/${transactionId}/prepare?${query}`, {});
      state.retry();
    } catch (failure) {
      setError(failure);
    } finally {
      setSaving(false);
    }
  }
  return (
    <>
      <PageHeader
        title="Financial evidence chain"
        eyebrow={transactionId}
        description="Stored transaction relationships and their synthetic document revisions."
        actions={
          <Link className="button subtle" to={`/intelligence/expenditure?${query}`}>
            Return to financial scope
          </Link>
        }
      />
      <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
        {state.data && (
          <>
            <section className="panel">
              <h2>Source records</h2>
              <ol>
                {state.data.nodes.map((node) => (
                  <li key={`${node.kind}-${node.record.id}`}>
                    <Link to={`/government/${node.kind}/${node.record.id}?${dates}`}>
                      {node.kind}: {node.record.id}
                    </Link>
                  </li>
                ))}
              </ol>
              <p>{state.data.notice}</p>
              {state.data.missing.map((item) => (
                <p key={item.kind}>
                  {item.kind}: {item.reason}
                </p>
              ))}
            </section>
            <section className="panel">
              <h2>Supporting documents</h2>
              {!state.data.documents.length && (
                <p>No document revisions have been registered for these source records.</p>
              )}
              <ul>
                {state.data.documents.map((item) => (
                  <li key={`${item.id}-${item.revision}`}>
                    <Link to={`/documents/${item.id}?${dates}`}>
                      {item.title} · Revision {item.revision}
                    </Link>{' '}
                    · {item.status}
                  </li>
                ))}
              </ul>
              {['admin', 'reviewer'].includes(user?.role) && (
                <>
                  <p>
                    Generate draft summaries from the stored synthetic records. These are not
                    independent authorizations or approval evidence.
                  </p>
                  <button className="button" onClick={prepare} disabled={saving}>
                    {saving ? 'Preparing…' : 'Prepare synthetic source summaries'}
                  </button>
                </>
              )}
              {error && <p role="alert">{error.message}</p>}
            </section>
          </>
        )}
      </AsyncState>
    </>
  );
}
