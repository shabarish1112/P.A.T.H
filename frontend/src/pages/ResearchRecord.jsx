import { useCallback } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AsyncState } from '../components/AsyncState';
import { PageHeader } from '../components/PageHeader';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';

export default function ResearchRecord() {
  const { identity } = useParams();
  const load = useCallback(
    (signal) => api.get(`/api/v1/research/records/${encodeURIComponent(identity)}`, { signal }),
    [identity],
  );
  const state = useApi(load, [identity]);
  return (
    <>
      <PageHeader
        title="Controlled research payment evidence"
        eyebrow={identity}
        description="Synthetic benchmark record; original national and baseline payments remain unchanged."
      />
      <Link className="button" to="/forensics/lab">
        Return to research laboratory
      </Link>
      <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
        {state.data && (
          <section className="panel">
            <h2>Stored benchmark evidence</h2>
            <p>
              Baseline provenance: {state.data.source_dataset_id} /{' '}
              {state.data.source_transaction_id}.
            </p>
            <p>
              <Link to={`/contractors/${state.data.contractor_id}`}>
                Contractor context: {state.data.contractor_id}
              </Link>
              {' · '}
              <Link to={`/projects/${state.data.project_id}`}>
                Project context: {state.data.project_id}
              </Link>
            </p>
            <pre className="research-record">{JSON.stringify(state.data, null, 2)}</pre>
            <p>Construction labels are protected and are not included in this record.</p>
          </section>
        )}
      </AsyncState>
    </>
  );
}
