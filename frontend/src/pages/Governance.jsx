import { useCallback, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { AsyncState } from '../components/AsyncState';
import { PageHeader } from '../components/PageHeader';
import { useApi } from '../hooks/useApi';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';

const root = '/api/v1/governance';
const caseSteps = {
  open: ['assigned'],
  assigned: ['under_review'],
  under_review: ['response_requested', 'findings_recorded'],
  response_requested: ['response_received'],
  response_received: ['under_review', 'findings_recorded'],
  findings_recorded: ['corrective_action', 'resolved'],
  corrective_action: ['resolved'],
  resolved: ['closed', 'under_review'],
  closed: ['reopened', 'appealed'],
  reopened: ['assigned', 'under_review'],
  appealed: ['under_review', 'resolved'],
};
const documentSteps = {
  draft: ['submitted', 'archived'],
  submitted: ['pending_verification', 'rejected'],
  pending_verification: ['verified', 'rejected'],
  verified: ['superseded', 'expired', 'archived'],
  rejected: ['draft', 'archived'],
  expired: ['draft', 'archived'],
  superseded: ['archived'],
};
const label = (text = '') => text.replaceAll('_', ' ');

export default function Governance({ kind }) {
  const { identity } = useParams();
  const [params, setParams] = useSearchParams();
  const { user } = useAuth();
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);
  const query = params.toString();
  const load = useCallback(
    (signal) => api.get(`${root}/${kind}${identity ? `/${identity}` : ''}?${query}`, { signal }),
    [kind, identity, query],
  );
  const state = useApi(load, [kind, identity, query]);
  const historyLoad = useCallback(
    (signal) =>
      identity
        ? api.get(`${root}/${kind}/${identity}/history?${query}`, { signal })
        : Promise.resolve(null),
    [kind, identity, query],
  );
  const history = useApi(historyLoad, [kind, identity, query]);
  const summaryLoad = useCallback(
    (signal) =>
      kind === 'cases' && !identity
        ? api.get(
            `${root}/cases/dashboard/summary?${new URLSearchParams({
              ...(new URLSearchParams(query).get('as_of') && {
                as_of: new URLSearchParams(query).get('as_of'),
              }),
              ...(new URLSearchParams(query).get('known_as_of') && {
                known_as_of: new URLSearchParams(query).get('known_as_of'),
              }),
            })}`,
            { signal },
          )
        : Promise.resolve(null),
    [kind, identity, query],
  );
  const summary = useApi(summaryLoad, [kind, identity, query]);
  const row = state.data;
  const writer = ['admin', 'reviewer'].includes(user?.role);
  async function submit(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    for (const key of Object.keys(values)) if (values[key] === '') delete values[key];
    for (const key of ['exposure_paise', 'recovery_paise']) {
      if (values[key] !== undefined) values[key] = Number(values[key]);
    }
    setSaving(true);
    setError(null);
    try {
      if (identity) {
        await api.post(`${root}/${kind}/${identity}/transitions`, {
          ...values,
          expected_revision: row.revision,
        });
      } else {
        await api.post(`${root}/${kind}`, values);
        event.target.reset();
      }
      state.retry();
      history.retry();
    } catch (failure) {
      setError(failure);
    } finally {
      setSaving(false);
    }
  }
  const steps = (kind === 'cases' ? caseSteps : documentSteps)[row?.status] || [];
  return (
    <>
      <PageHeader
        title={
          identity ? row?.title || 'Record' : kind === 'cases' ? 'Compliance cases' : 'Documents'
        }
        description="Synthetic demonstration records. Observations are separate from confirmed findings."
        actions={
          <>
            <Link className="button subtle" to="/compliance">
              Cases
            </Link>
            <Link className="button subtle" to="/documents">
              Documents
            </Link>
          </>
        }
      />
      {summary.data && (
        <section className="panel">
          <h2>Dataset compliance snapshot</h2>
          <p>{summary.data.definition}</p>
          <p>{summary.data.scope_notice}</p>
          <div className="metric-grid">
            {Object.entries(summary.data.compliance_statuses).map(([key, count]) => (
              <article className="metric-card" key={key}>
                <span>{label(key)}</span>
                <strong>{count}</strong>
              </article>
            ))}
          </div>
          <p>
            {Object.entries(summary.data.case_statuses)
              .map(([key, count]) => `${count} ${label(key)} cases`)
              .join(' � ')}
          </p>
        </section>
      )}
      {summary.error && <p role="alert">{summary.error.message}</p>}
      <section className="panel">
        <form
          key={query}
          onSubmit={(event) => {
            event.preventDefault();
            const next = new URLSearchParams(params);
            for (const [key, value] of new FormData(event.currentTarget)) {
              if (value) next.set(key, value);
              else next.delete(key);
            }
            next.delete('after');
            setParams(next);
          }}
          className="governance-filters"
        >
          <label>
            Effective on
            <input type="date" name="as_of" defaultValue={params.get('as_of') || ''} />
          </label>
          <label>
            Known on
            <input type="date" name="known_as_of" defaultValue={params.get('known_as_of') || ''} />
          </label>
          {!identity && (
            <label>
              Contractor ID
              <input name="contractor_id" defaultValue={params.get('contractor_id') || ''} />
            </label>
          )}
          <button className="button" type="submit">
            Apply scope
          </button>
          <button className="button subtle" type="button" onClick={() => setParams({})}>
            Reset scope
          </button>
        </form>
      </section>
      <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
        {identity && row?.id === identity ? (
          <section className="panel">
            <h2>
              {label(row.status)} · Revision {row.revision}
            </h2>
            <p>{row.description || row.change_note}</p>
            {row.contractor_id && (
              <Link to={`/contractors/${row.contractor_id}?${query}`}>{row.contractor_id}</Link>
            )}
            {kind === 'documents' && <DocumentPreview identity={identity} query={query} />}
            <h3>Revision history</h3>
            <AsyncState loading={history.loading} error={history.error} onRetry={history.retry}>
              <ol>
                {history.data?.items?.map((item) => (
                  <li key={item.revision}>
                    {kind === 'documents' ? (
                      <Link
                        to={`?${new URLSearchParams({ ...Object.fromEntries(params), revision: String(item.revision) })}`}
                      >
                        Revision {item.revision}
                      </Link>
                    ) : (
                      `Revision ${item.revision}`
                    )}
                    : {label(item.status)} · {item.effective_from} · {item.change_note}
                  </li>
                ))}
              </ol>
            </AsyncState>
          </section>
        ) : (
          <section className="panel">
            <h2>Records</h2>
            {!row?.items?.length && (
              <p>No records in this scope. Authorized reviewers can register a record below.</p>
            )}
            <ul>
              {row?.items?.map((item) => (
                <li key={item.id}>
                  <Link
                    to={`/${kind === 'cases' ? 'compliance' : 'documents'}/${item.id}?${query}`}
                  >
                    {item.title}
                  </Link>{' '}
                  · {label(item.status)} · Revision {item.revision}
                </li>
              ))}
            </ul>
            {row?.next_cursor && (
              <button
                className="button"
                onClick={() => {
                  const next = new URLSearchParams(params);
                  next.set('after', row.next_cursor);
                  setParams(next);
                }}
              >
                Next records
              </button>
            )}
          </section>
        )}
      </AsyncState>
      {writer && (!identity || (row?.id === identity && steps.length > 0)) && (
        <section className="panel">
          <h2>{identity ? 'Record a transition' : 'Register a synthetic record'}</h2>
          <form onSubmit={submit} className="governance-form">
            {identity ? (
              <>
                <label>
                  Next status
                  <select name="to_status" required>
                    {steps.map((step) => (
                      <option key={step} value={step}>
                        {label(step)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Reason
                  <textarea name="note" required minLength={3} maxLength={2000} />
                </label>
                {kind === 'cases' && (
                  <>
                    <label>
                      Contractor response
                      <textarea name="response" maxLength={8000} />
                    </label>
                    <label>
                      Nature of finding
                      <select name="finding_type">
                        {['observation', 'allegation', 'confirmed_finding', 'exonerated'].map(
                          (item) => (
                            <option key={item} value={item}>
                              {label(item)}
                            </option>
                          ),
                        )}
                      </select>
                    </label>
                  </>
                )}
              </>
            ) : (
              <>
                <label>
                  Title
                  <input name="title" required minLength={3} maxLength={180} />
                </label>
                {kind === 'cases' ? (
                  <>
                    <label>
                      Contractor ID
                      <input name="contractor_id" required />
                    </label>
                    <label>
                      Category
                      <select name="category">
                        {[
                          'audit_observation',
                          'inspection',
                          'compliance',
                          'dispute',
                          'arbitration',
                          'recovery',
                          'penalty',
                          'suspension',
                          'debarment',
                          'appeal',
                        ].map((item) => (
                          <option key={item} value={item}>
                            {label(item)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Financial exposure (paise)
                      <input
                        name="exposure_paise"
                        type="number"
                        min="0"
                        step="1"
                        max="1000000000000000"
                      />
                    </label>
                    <label>
                      Observation
                      <textarea name="description" required minLength={10} maxLength={4000} />
                    </label>
                  </>
                ) : (
                  <>
                    <label>
                      Entity type
                      <select name="entity_type">
                        {[
                          'contractors',
                          'agencies',
                          'departments',
                          'projects',
                          'tenders',
                          'contracts',
                          'invoices',
                          'transactions',
                          'cases',
                        ].map((item) => (
                          <option key={item}>{item}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Entity ID
                      <input name="entity_id" required />
                    </label>
                    <label>
                      Document category
                      <select name="category">
                        {[
                          'incorporation',
                          'registration',
                          'enlistment',
                          'renewal',
                          'classification',
                          'ownership',
                          'signatory',
                          'technical_qualification',
                          'equipment',
                          'experience',
                          'financial_statement',
                          'solvency',
                          'bank_guarantee',
                          'performance_security',
                          'invoice',
                          'running_account_bill',
                          'final_bill',
                          'payment_authorization',
                          'recovery_statement',
                          'reconciliation',
                          'tender_notice',
                          'corrigendum',
                          'bid',
                          'technical_evaluation',
                          'financial_evaluation',
                          'award_decision',
                          'acceptance',
                          'work_order',
                          'agreement',
                          'amendment',
                          'boq',
                          'administrative_approval',
                          'technical_sanction',
                          'measurement',
                          'inspection',
                          'progress',
                          'completion',
                          'handover',
                          'settlement',
                          'audit_observation',
                          'compliance_notice',
                          'show_cause',
                          'response',
                          'investigation',
                          'penalty',
                          'recovery',
                          'suspension',
                          'appeal',
                          'reinstatement',
                          'case_closure',
                        ].map((item) => (
                          <option key={item} value={item}>
                            {label(item)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Issue date
                      <input type="date" name="issue_date" required />
                    </label>
                    <label>
                      Access
                      <select name="access_classification">
                        <option>public</option>
                        <option>internal</option>
                        <option>restricted</option>
                      </select>
                    </label>
                    <label>
                      Document text
                      <textarea name="body" required maxLength={20000} />
                    </label>
                  </>
                )}
              </>
            )}
            {error && <p role="alert">{error.message}</p>}
            <button className="button" disabled={saving}>
              {saving ? 'Saving…' : 'Save new revision'}
            </button>
          </form>
        </section>
      )}
    </>
  );
}

function DocumentPreview({ identity, query }) {
  const load = useCallback(
    (signal) => api.get(`/api/v1/governance/documents/${identity}/preview?${query}`, { signal }),
    [identity, query],
  );
  const state = useApi(load, [identity, query]);
  const [downloadError, setDownloadError] = useState(null);
  return (
    <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
      {downloadError && <p role="alert">{downloadError.message}</p>}
      <pre className="document-preview">{state.data?.content}</pre>
      {state.data && (
        <button
          className="button subtle"
          onClick={async () => {
            try {
              const data = await api.get(
                `/api/v1/governance/documents/${identity}/preview?${query}&download=true`,
              );
              const url = URL.createObjectURL(
                new Blob([data.content], { type: 'text/plain;charset=utf-8' }),
              );
              const link = document.createElement('a');
              link.href = url;
              link.download = 'synthetic-document.txt';
              link.click();
              URL.revokeObjectURL(url);
            } catch (error) {
              setDownloadError(error);
            }
          }}
        >
          Download synthetic document
        </button>
      )}
    </AsyncState>
  );
}
