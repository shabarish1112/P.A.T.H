import { useCallback, useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { AsyncState } from '../components/AsyncState';
import { DataTable } from '../components/DataTable';
import { PageHeader } from '../components/PageHeader';
import { EvaluationCurve, RelationshipDiagram } from '../components/ForensicVisuals';
import { ResearchDiagnostics } from '../components/ResearchDiagnostics';
import { useAuth } from '../contexts/AuthContext';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';

const root = '/api/v1/forensics';
const grains = [
  'transactions',
  'invoices',
  'contracts',
  'contractors',
  'projects',
  'agencies',
  'relationships',
];
const statuses = [
  'assigned',
  'under_review',
  'requires_evidence',
  'legitimate_unusual',
  'data_inconsistency',
  'escalated',
  'resolved',
  'closed',
];
const entityPath = (kind, id) =>
  kind === 'research-record'
    ? `/forensics/research-record/${encodeURIComponent(id)}`
    : `${['contractors', 'projects', 'agencies'].includes(kind) ? '' : '/government'}/${kind}/${encodeURIComponent(id)}`;
function value(item) {
  return item == null ? 'Unavailable' : typeof item === 'number' ? item.toFixed(3) : String(item);
}

export default function Forensics() {
  const { mode, identity } = useParams();
  return <ForensicView key={`${mode || 'lab'}:${identity || ''}`} />;
}

function ForensicView() {
  const { mode = 'lab', identity } = useParams();
  const [params, setParams] = useSearchParams();
  const { user } = useAuth();
  const admin = user?.role === 'admin';
  const writer = ['admin', 'reviewer'].includes(user?.role);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState(null);
  const [thresholdModel, setThresholdModel] = useState(null);
  const [preview, setPreview] = useState(null);
  const query = params.toString();
  const path =
    mode === 'alerts'
      ? `/alerts${identity ? `/${identity}` : ''}?${query}`
      : mode === 'graph'
        ? `/graph/${encodeURIComponent(params.get('contractor_id') || 'SYN-CON-0')}?${new URLSearchParams([...params].filter(([key]) => key === 'as_of'))}`
        : '/models';
  const load = useCallback((signal) => api.get(root + path, { signal }), [path]);
  const state = useApi(load, [path]);
  const loadJobs = useCallback(
    (signal) =>
      admin && mode === 'lab'
        ? api.get(root + '/jobs', { signal })
        : Promise.resolve({ items: [] }),
    [admin, mode],
  );
  const jobs = useApi(loadJobs, [admin, mode]);
  const loadEvaluations = useCallback(
    (signal) =>
      admin && mode === 'lab'
        ? api.get(root + '/evaluations', { signal })
        : Promise.resolve({ items: [] }),
    [admin, mode],
  );
  const evaluations = useApi(loadEvaluations, [admin, mode]);
  const activeJobs = jobs.data?.items?.some((job) => ['queued', 'running'].includes(job.status));
  const retryJobs = jobs.retry;
  const retryState = state.retry;
  useEffect(() => {
    if (!activeJobs) return undefined;
    const timer = window.setTimeout(() => {
      retryJobs();
      retryState();
    }, 2000);
    return () => window.clearTimeout(timer);
  }, [activeJobs, jobs.data, retryJobs, retryState]);
  async function perform(action) {
    setBusy(true);
    setError(null);
    setMessage('');
    try {
      const result = await action();
      setMessage(result?.status || result?.notice || 'Operation completed.');
      state.retry();
      jobs.retry();
      evaluations.retry();
      return result;
    } catch (failure) {
      setError(failure);
      return null;
    } finally {
      setBusy(false);
    }
  }
  async function train(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = Object.fromEntries(form);
    body.algorithms = form.getAll('algorithms');
    for (const key of ['max_rows', 'n_estimators', 'max_samples', 'seed', 'threshold_percentile'])
      body[key] = Number(body[key]);
    await perform(() => api.post(root + '/jobs', body));
  }
  async function review(event) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    await perform(() =>
      api.post(`${root}/alerts/${identity}/review`, {
        ...form,
        expected_revision: state.data.revision,
      }),
    );
  }
  async function threshold(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    const history = await perform(() => api.get(`${root}/models/${thresholdModel}/thresholds`));
    if (!history) return;
    const result = await perform(() =>
      api.post(`${root}/models/${thresholdModel}/threshold`, {
        percentile: Number(data.percentile),
        reason: data.reason,
        expected_revision: history.items[0]?.revision || 0,
        apply: data.apply === 'on',
      }),
    );
    if (result) setPreview(result);
  }
  const modelRows = state.data?.items || [];
  return (
    <>
      <PageHeader
        title={
          mode === 'lab'
            ? 'Forensic model laboratory'
            : mode === 'graph'
              ? 'Historical relationship intelligence'
              : identity
                ? 'Forensic alert investigation'
                : 'Forensic anomaly explorer'
        }
        eyebrow="Synthetic research"
        description="Unusual observations require review. Model scores are not probabilities or findings of wrongdoing."
      />
      <nav className="heading-actions" aria-label="Forensic workspace">
        <Link className="button subtle" to="/forensics/lab">
          Models and evaluation
        </Link>
        <Link className="button subtle" to="/forensics/alerts">
          Persisted alerts
        </Link>
        <Link className="button subtle" to="/forensics/graph">
          Relationships
        </Link>
        <Link className="button subtle" to="/control">
          ML Control Center
        </Link>
      </nav>
      {error && <p role="alert">{error.message}</p>}
      {message && <p role="status">{message}</p>}
      {mode === 'lab' && admin && <ResearchDiagnostics />}
      {mode === 'lab' && admin && (
        <section className="panel">
          <h2>Historical training configuration</h2>
          <p>
            Each grain trains separately. Feature generation, frozen preprocessing, chronological
            evaluation and JSON registration run as one persisted job. CPU execution only.
          </p>
          <form className="intelligence-filters" onSubmit={train}>
            <label>
              Analytical grain
              <select name="entity_type">
                {grains.map((grain) => (
                  <option key={grain}>{grain}</option>
                ))}
              </select>
            </label>
            {[
              ['train_through', 'Train through', '2021-03-31'],
              ['validation_through', 'Validate through', '2023-03-31'],
              ['test_through', 'Test through', '2026-11-26'],
            ].map(([name, label, initial]) => (
              <label key={name}>
                {label}
                <input name={name} type="date" defaultValue={initial} required />
              </label>
            ))}
            {[
              ['max_rows', 'Maximum sampled snapshots', 900, 30, 200000],
              ['n_estimators', 'Isolation trees', 32, 8, 256],
              ['max_samples', 'Samples per tree', 128, 8, 1024],
              ['seed', 'Random seed', 42, 0, 2147483647],
              ['threshold_percentile', 'Validation threshold percentile', 95, 50, 99.9],
            ].map(([name, label, initial, min, max]) => (
              <label key={name}>
                {label}
                <input
                  name={name}
                  type="number"
                  step={name === 'threshold_percentile' ? '.1' : '1'}
                  defaultValue={initial}
                  min={min}
                  max={max}
                  required
                />
              </label>
            ))}
            <fieldset>
              <legend>Detectors</legend>
              {['if', 'eif', 'dif', 'statistical'].map((algorithm) => (
                <label key={algorithm}>
                  <input type="checkbox" name="algorithms" value={algorithm} defaultChecked />
                  {algorithm.toUpperCase()}
                </label>
              ))}
            </fieldset>
            <button className="button" disabled={busy || activeJobs}>
              Generate, train, evaluate and register
            </button>
          </form>
          <h3>Actual job stages</h3>
          {jobs.error && <p role="alert">{jobs.error.message}</p>}
          {!jobs.data?.items?.length && (
            <p>No research jobs yet. Submit a bounded smoke run first.</p>
          )}
          {jobs.data?.items?.map((job) => (
            <article key={job.id}>
              <strong>{job.status}</strong> · {job.stage} · {job.processed} snapshots · {job.id}
              {['queued', 'running'].includes(job.status) && (
                <button
                  className="button subtle"
                  onClick={() => perform(() => api.post(`${root}/jobs/${job.id}/cancel`, {}))}
                >
                  Cancel safely
                </button>
              )}
            </article>
          ))}
        </section>
      )}
      <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
        {mode === 'lab' && state.data && (
          <>
            <section className="panel">
              <h2>Model registry and comparison</h2>
              <p>
                Scores use a frozen validation empirical rank. Higher means more unusual. Default
                thresholds use validation only. Activate only after reviewing quality and cost;
                activation also supports rollback to an earlier registered model.
              </p>
              <DataTable
                label="Forensic model registry"
                rows={modelRows}
                rowKey={(row) => row.id}
                columns={[
                  { key: 'algorithm', label: 'Detector' },
                  { key: 'entity_type', label: 'Grain' },
                  { key: 'id', label: 'Model version' },
                  {
                    key: 'active',
                    label: 'Active',
                    render: (row) => (row.active ? 'Active' : 'Registered'),
                  },
                  {
                    key: 'split_counts',
                    label: 'Train / validation / test',
                    render: (row) => Object.values(row.split_counts).join(' / '),
                  },
                  {
                    key: 'training_seconds',
                    label: 'Training seconds',
                    render: (row) => value(row.training_seconds),
                  },
                  {
                    key: 'actions',
                    label: 'Authorized actions',
                    render: (row) =>
                      admin ? (
                        <div className="heading-actions">
                          <button
                            className="button subtle"
                            disabled={busy}
                            onClick={() =>
                              perform(() => api.post(`${root}/models/${row.id}/evaluate`, {}))
                            }
                          >
                            Evaluate labels
                          </button>
                          <button
                            className="button subtle"
                            disabled={busy || !row.promotion_eligible}
                            onClick={() =>
                              perform(() => api.post(`${root}/models/${row.id}/activate`, {}))
                            }
                          >
                            Activate / rollback
                          </button>
                          <button
                            className="button subtle"
                            disabled={busy}
                            onClick={() =>
                              perform(() =>
                                api.post(
                                  `${root}/models/${row.id}/inference`,
                                  {},
                                  { timeoutMs: 120000 },
                                ),
                              )
                            }
                          >
                            Run inference
                          </button>
                          <button
                            className="button subtle"
                            onClick={() => {
                              setThresholdModel(row.id);
                              setPreview(null);
                            }}
                          >
                            Threshold preview
                          </button>
                        </div>
                      ) : (
                        'Administrator required'
                      ),
                  },
                ]}
              />
            </section>
            {thresholdModel && (
              <section className="panel">
                <h2>Validation-only threshold management</h2>
                <p>
                  Model {thresholdModel}. Changing thresholds preserves earlier alerts and
                  decisions.
                </p>
                <form onSubmit={threshold} className="intelligence-filters">
                  <label>
                    Percentile
                    <input
                      type="number"
                      name="percentile"
                      min="50"
                      max="99.9"
                      step=".1"
                      defaultValue="95"
                      required
                    />
                  </label>
                  <label>
                    Reason
                    <textarea name="reason" minLength={10} required />
                  </label>
                  <label>
                    <input type="checkbox" name="apply" />
                    Apply a new immutable threshold revision
                  </label>
                  <button className="button" disabled={busy}>
                    Preview / apply threshold
                  </button>
                </form>
                {preview && (
                  <p>
                    Validation observations: {preview.validation_preview.observations} · alerts:{' '}
                    {preview.validation_preview.alerts} · revision: {preview.revision} ·{' '}
                    {preview.applied ? 'Applied' : 'Preview only'}
                  </p>
                )}
              </section>
            )}
            {admin && (
              <section className="panel">
                <h2>Protected synthetic evaluation</h2>
                <p>
                  Scenario labels are read only by the separate evaluator identity. Synthetic
                  results do not establish real-world detection accuracy. Missing label classes make
                  PR/ROC metrics unavailable.
                </p>
                {evaluations.error && <p role="alert">{evaluations.error.message}</p>}
                {!evaluations.data?.items?.length && (
                  <p>
                    No protected evaluations yet. Use Evaluate labels after registration; an
                    authorized evaluator connection is required.
                  </p>
                )}
                {evaluations.data?.items?.map((item) => (
                  <details key={item.id}>
                    <summary>
                      Model {item.model_id} · {item.ground_truth_rows} protected scenario rows
                    </summary>
                    <DataTable
                      label={`Evaluation ${item.model_id}`}
                      rows={Object.entries(item.splits).map(([split, metrics]) => ({
                        split,
                        ...metrics,
                      }))}
                      rowKey={(row) => row.split}
                      columns={[
                        'split',
                        'observations',
                        'positives',
                        'prevalence',
                        'precision',
                        'recall',
                        'f1',
                        'pr_auc',
                        'false_positive_rate',
                        'precision_at_k',
                      ].map((key) => ({
                        key,
                        label: key.replaceAll('_', ' '),
                        render: (row) => value(row[key]),
                      }))}
                    />
                    <EvaluationCurve
                      title="Test precision–recall"
                      points={item.splits.test.pr_curve}
                      xLabel="Recall"
                      yLabel="Precision"
                    />
                    <EvaluationCurve
                      title="Test ROC"
                      points={item.splits.test.roc_curve}
                      xLabel="False positive rate"
                      yLabel="True positive rate"
                    />
                    {item.splits.test.confusion_matrix && (
                      <p>
                        Test confusion matrix [true negative, false positive; false negative, true
                        positive]:{' '}
                        {item.splits.test.confusion_matrix.map((row) => row.join(', ')).join('; ')}
                      </p>
                    )}
                  </details>
                ))}
              </section>
            )}
          </>
        )}
        {mode === 'alerts' && !identity && state.data && (
          <section className="panel">
            <h2>Persisted model observations</h2>
            <p>
              {state.data.total} detections in the selected scope. Correlation groups preserve
              individual detections and do not sum exposure repeatedly.
            </p>
            <form
              className="intelligence-filters"
              onSubmit={(event) => {
                event.preventDefault();
                setParams(
                  Object.fromEntries(
                    [...new FormData(event.currentTarget)].filter(([, entry]) => entry),
                  ),
                );
              }}
            >
              <label>
                Entity type
                <select name="entity_type" defaultValue={params.get('entity_type') || ''}>
                  <option value="">All grains</option>
                  {grains.map((grain) => (
                    <option key={grain}>{grain}</option>
                  ))}
                </select>
              </label>
              {['contractor_id', 'agency_id', 'project_id', 'model_id'].map((key) => (
                <label key={key}>
                  {key.replaceAll('_', ' ')}
                  <input name={key} defaultValue={params.get(key) || ''} />
                </label>
              ))}
              <label>
                Review status
                <select name="review_status">
                  <option value="">All statuses</option>
                  <option value="pending">pending</option>
                  {statuses.map((status) => (
                    <option key={status}>{status}</option>
                  ))}
                </select>
              </label>
              <button className="button">Apply alert filters</button>
            </form>
            <DataTable
              label="Forensic alerts"
              rows={state.data.items}
              rowKey={(row) => row.id}
              columns={[
                {
                  key: 'entity_id',
                  label: 'Observation',
                  render: (row) => <Link to={`/forensics/alerts/${row.id}`}>{row.entity_id}</Link>,
                },
                { key: 'entity_type', label: 'Grain' },
                { key: 'algorithm', label: 'Model' },
                { key: 'observation_date', label: 'Observed' },
                { key: 'score', label: 'Unusualness score', render: (row) => value(row.score) },
                { key: 'review_status', label: 'Human status' },
              ]}
            />
            {state.data.next_cursor && (
              <button
                className="button"
                onClick={() =>
                  setParams({ ...Object.fromEntries(params), after: state.data.next_cursor })
                }
              >
                Next alerts
              </button>
            )}
          </section>
        )}
        {mode === 'alerts' && identity && state.data && (
          <>
            <section className="panel">
              <h2>
                {state.data.entity_id} · {state.data.priority}
              </h2>
              <p>{state.data.notice}</p>
              <p>
                Model {state.data.algorithm} · score {value(state.data.score)} · threshold{' '}
                {value(state.data.threshold)} · observed {state.data.observation_date}
              </p>
              <p>{state.data.explanation_method}</p>
              <DataTable
                label="Supporting feature observations"
                rows={state.data.observations}
                rowKey={(row) => row.feature}
                columns={['feature', 'observed', 'training_median', 'robust_deviation'].map(
                  (key) => ({
                    key,
                    label: key.replaceAll('_', ' '),
                    render: (row) => value(row[key]),
                  }),
                )}
              />
              <h3>Stored financial evidence</h3>
              {state.data.source_lineage.map((source) => (
                <p key={`${source.kind}:${source.id}`}>
                  <Link to={entityPath(source.kind, source.id)}>
                    {source.kind}: {source.id}
                  </Link>
                </p>
              ))}
              {Object.entries(state.data.context).map(([key, id]) => (
                <p key={key}>
                  <Link
                    to={entityPath(
                      {
                        contractor_id: 'contractors',
                        agency_id: 'agencies',
                        project_id: 'projects',
                        invoice_id: 'invoices',
                        contract_id: 'contracts',
                      }[key] || 'geography',
                      id,
                    )}
                  >
                    {key.replaceAll('_', ' ')}: {id}
                  </Link>
                </p>
              ))}
              {state.data.context.contractor_id && (
                <Link
                  to={`/forensics/graph?contractor_id=${state.data.context.contractor_id}&as_of=${state.data.observation_date}`}
                >
                  Inspect historical relationship graph
                </Link>
              )}
              <p>
                Missing evidence:{' '}
                {state.data.missing_features.join(', ') || 'No missing schema features'}. Training
                median comparisons are context, not model attribution.
              </p>
              <p>
                {state.data.related_detections.length} correlated detections. Human decisions remain
                separate from synthetic labels.
              </p>
            </section>
            <section className="panel">
              <h2>Immutable human validation history</h2>
              {!state.data.reviews.length && (
                <p>
                  No review yet. An authorized reviewer can record the first evidence-backed
                  decision.
                </p>
              )}
              {state.data.reviews.map((item) => (
                <article key={item.revision}>
                  <strong>
                    Revision {item.revision}: {item.status}
                  </strong>
                  <p>{item.note}</p>
                  <p>{item.recorded_at}</p>
                </article>
              ))}
              {writer && (
                <form className="intelligence-filters" onSubmit={review}>
                  <label>
                    Outcome
                    <select name="status">
                      {statuses.map((status) => (
                        <option key={status}>{status}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Evidence and reason
                    <textarea name="note" minLength={10} maxLength={2000} required />
                  </label>
                  <button className="button" disabled={busy}>
                    Record validation revision
                  </button>
                </form>
              )}
            </section>
          </>
        )}
        {mode === 'graph' && state.data && (
          <section className="panel">
            <h2>Evidence-backed contractor subgraph</h2>
            <p>{state.data.notice}</p>
            <form
              className="intelligence-filters"
              onSubmit={(event) => {
                event.preventDefault();
                setParams(Object.fromEntries(new FormData(event.currentTarget)));
              }}
            >
              <label>
                Contractor ID
                <input
                  name="contractor_id"
                  defaultValue={params.get('contractor_id') || 'SYN-CON-0'}
                  required
                />
              </label>
              <label>
                Historical cutoff
                <input
                  type="date"
                  name="as_of"
                  defaultValue={params.get('as_of') || '2026-11-26'}
                  required
                />
              </label>
              <button className="button">Reconstruct stored relationships</button>
            </form>
            <p>
              {state.data.nodes.length} nodes · {state.data.edges.length} evidence edges ·{' '}
              {state.data.components.length} connected components in this bounded subgraph.
            </p>
            <RelationshipDiagram nodes={state.data.nodes} edges={state.data.edges} />
            <DataTable
              label="Historical graph edges"
              rows={state.data.edges}
              rowKey={(row) => `${row.source}-${row.target}-${row.evidence.id}`}
              columns={[
                { key: 'source', label: 'From' },
                { key: 'relationship', label: 'Stored relationship' },
                { key: 'target', label: 'To' },
                { key: 'effective_from', label: 'Effective' },
                {
                  key: 'evidence',
                  label: 'Evidence',
                  render: (row) => (
                    <Link to={entityPath(row.evidence.kind, row.evidence.id)}>
                      {row.evidence.id}
                    </Link>
                  ),
                },
              ]}
            />
          </section>
        )}
      </AsyncState>
    </>
  );
}
