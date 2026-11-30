import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { AsyncState } from './AsyncState';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';

export function ForensicProfile({ identity }) {
  const [open, setOpen] = useState(false);
  const load = useCallback(
    (signal) =>
      open
        ? api.get(
            `/api/v1/forensics/alerts?contractor_id=${encodeURIComponent(identity)}&limit=5`,
            { signal },
          )
        : Promise.resolve(null),
    [open, identity],
  );
  const state = useApi(load, [open, identity]);
  return (
    <details className="panel" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Forensic intelligence and human validation</summary>
      <p>
        Model observations remain separate from financial rule assessments. No automated
        blacklisting is applied.
      </p>
      <AsyncState loading={open && state.loading} error={state.error} onRetry={state.retry}>
        {state.data && (
          <>
            <p>{state.data.total} recorded model detections for this contractor.</p>
            {!state.data.items.length && (
              <p>
                No model detections have been recorded. Generate historical features and run a
                registered model in the forensic laboratory.
              </p>
            )}
            {state.data.items.map((row) => (
              <p key={row.id}>
                <Link to={`/forensics/alerts/${row.id}`}>
                  {row.entity_id} · {row.algorithm} · {row.review_status}
                </Link>
              </p>
            ))}
          </>
        )}
      </AsyncState>
      <Link to={`/forensics/graph?contractor_id=${identity}`}>
        Inspect historical relationships
      </Link>
      {' · '}
      <Link to={`/forensics/alerts?contractor_id=${identity}`}>All historical detections</Link>
    </details>
  );
}
