import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import { AsyncState } from './AsyncState';
import { DataTable } from './DataTable';
import { EvaluationCurve } from './ForensicVisuals';

const prefix = '/api/v1/research';
const number = (value) =>
  value == null ? 'Unavailable' : typeof value === 'number' ? value.toFixed(3) : String(value);
export function ResearchDiagnostics() {
  const load = useCallback((signal) => api.get(prefix + '/status', { signal }), []);
  const state = useApi(load, []);
  const selected = state.data?.benchmarks?.[0];
  const benchmarkId = selected?.id;
  const loadExperiments = useCallback(
    (signal) =>
      benchmarkId
        ? api.get(`${prefix}/experiments?benchmark_id=${benchmarkId}`, { signal })
        : Promise.resolve(null),
    [benchmarkId],
  );
  const experiments = useApi(loadExperiments, [selected?.id]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [message, setMessage] = useState('');
  const [capacity, setCapacity] = useState(null);
  const retry = state.retry;
  const retryExperiments = experiments.retry;
  const running = state.data?.jobs?.some((job) => ['queued', 'running'].includes(job.status));
  useEffect(() => {
    if (!running) return undefined;
    const timer = window.setTimeout(() => {
      retry();
      retryExperiments();
    }, 2000);
    return () => window.clearTimeout(timer);
  }, [running, state.data, retry, retryExperiments]);
  async function action(path, body, refresh = true) {
    setBusy(true);
    setError(null);
    try {
      const result = await api.post(prefix + path, body);
      setMessage(result.status || 'Research result recorded.');
      if (refresh) {
        retry();
        retryExperiments();
      }
      return result;
    } catch (failure) {
      setError(failure);
      return null;
    } finally {
      setBusy(false);
    }
  }
  async function run(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    await action('/experiments', {
      benchmark_id: selected.id,
      seeds: values.seeds.split(',').map((seed) => Number(seed.trim())),
      objective: values.objective,
      review_capacity: Number(values.review_capacity),
    });
  }
  async function simulate(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const result = await action(
      '/capacity',
      {
        candidate_id: values.candidate_id,
        threshold: Number(values.threshold),
        daily_capacity: Number(values.daily_capacity),
      },
      false,
    );
    if (result) setCapacity(result);
  }
  const diagnostic = state.data?.diagnostics;
  const report = experiments.data?.report;
  const quality = report?.feature_quality?.train || diagnostic?.feature_quality?.train;
  const candidates = experiments.data?.items || [];
  return (
    <section className="panel">
      <h2>Detection diagnostics and locked research</h2>
      <p>
        Original zero-recall results remain unchanged. Training and validation choose
        configurations; the new final holdout opens only after selection is frozen. These are
        controlled synthetic experiments.
      </p>
      {error && <p role="alert">{error.message}</p>}
      {message && <p role="status">{message}</p>}
      <AsyncState loading={state.loading} error={state.error} onRetry={retry}>
        <details>
          <summary>Ground-truth coverage and label survival</summary>
          {!diagnostic ? (
            <>
              <p>No protected diagnostic has been recorded for this dataset.</p>
              <button className="button" disabled={busy} onClick={() => action('/diagnose', {})}>
                Audit original zero-recall benchmark
              </button>
            </>
          ) : (
            <>
              <p>
                {diagnostic.ground_truth.scenario_records} scenario records ·{' '}
                {diagnostic.ground_truth.unique_positive_transactions} unique positive transactions
                · {diagnostic.ground_truth.duplicates} duplicates.
              </p>
              <DataTable
                label="Label survival"
                rows={Object.entries(diagnostic.survival)
                  .filter(([, value]) => typeof value === 'number')
                  .map(([stage, count]) => ({ stage, count }))}
                rowKey={(row) => row.stage}
                columns={[
                  { key: 'stage', label: 'Pipeline stage' },
                  { key: 'count', label: 'Positive observations' },
                ]}
              />
              <p>
                Category coverage:{' '}
                {Object.entries(diagnostic.ground_truth.categories)
                  .map(([name, count]) => `${name}: ${count}`)
                  .join(', ')}
                .
              </p>
              {diagnostic.confirmed.map((finding) => (
                <p key={finding}>{finding}</p>
              ))}
            </>
          )}
        </details>
        <details>
          <summary>Original false negatives and score ranking</summary>
          {!diagnostic ? (
            <p>Run the preserved-benchmark diagnostic first.</p>
          ) : (
            diagnostic.models.map((model) => (
              <details key={model.model_id}>
                <summary>
                  {model.algorithm} · preserved model {model.model_id}
                </summary>
                <DataTable
                  label={`Original positive ranks ${model.algorithm}`}
                  rows={model.splits.test.positive_details}
                  rowKey={(row) => row.entity_id}
                  columns={[
                    {
                      key: 'entity_id',
                      label: 'Transaction',
                      render: (row) => (
                        <Link to={`/investigation/${row.entity_id}`}>{row.entity_id}</Link>
                      ),
                    },
                    ...['source_hour', 'raw_score', 'normalized_score', 'rank', 'detected'].map(
                      (key) => ({
                        key,
                        label: key.replaceAll('_', ' '),
                        render: (row) => number(row[key]),
                      }),
                    ),
                  ]}
                />
                <p>
                  The defining processing-hour observation was absent from the original model
                  schema. These inspected examples are diagnostic only.
                </p>
              </details>
            ))
          )}
        </details>
        <details>
          <summary>Feature quality and historical availability</summary>
          {!quality ? (
            <p>Run the diagnostic or sealed experiment to compute actual feature distributions.</p>
          ) : (
            <>
              <DataTable
                label="Research feature quality"
                rows={Object.entries(quality.features).map(([name, value]) => ({ name, ...value }))}
                rowKey={(row) => row.name}
                columns={[
                  'name',
                  'observations',
                  'missing_fraction',
                  'minimum',
                  'maximum',
                  'variance',
                  'cardinality',
                  'constant',
                ].map((key) => ({
                  key,
                  label: key.replaceAll('_', ' '),
                  render: (row) => number(row[key]),
                }))}
              />
              <p>
                {quality.high_correlations.length} feature pairs have absolute correlation at least
                0.95. Preprocessing uses training data only.
              </p>
            </>
          )}
        </details>
        <details open>
          <summary>Sealed benchmark and experiment configuration</summary>
          {!selected ? (
            <p>
              No staged research benchmark is available. An authorized maintenance operator must
              construct the immutable research cohort; operational records are not rewritten.
            </p>
          ) : (
            <>
              <p>
                {selected.id} · {selected.status} · source baseline {selected.source_dataset_id}.
              </p>
              <p>
                Configuration checksum: {selected.configuration_checksum}. Final holdout:{' '}
                {selected.selection_frozen
                  ? 'Locked / consumed; tuning is disabled'
                  : 'Sealed; individual test labels are not used for selection'}
                .
              </p>
              <form className="intelligence-filters" onSubmit={run}>
                <label>
                  Research seeds
                  <input name="seeds" defaultValue="42,77,113" required />
                </label>
                <label>
                  Validation objective
                  <select name="objective">
                    <option value="balanced">Balanced F1</option>
                    <option value="high_recall">High recall with bounded alert volume</option>
                    <option value="high_precision">High precision</option>
                    <option value="capacity">Review capacity</option>
                  </select>
                </label>
                <label>
                  Validation review capacity
                  <input
                    name="review_capacity"
                    type="number"
                    min="1"
                    max="500"
                    defaultValue="50"
                    required
                  />
                </label>
                <button
                  className="button"
                  disabled={busy || running || Boolean(selected.selection_frozen)}
                >
                  Run locked research experiment
                </button>
              </form>
              {state.data.jobs.map((job) => (
                <p key={job.id}>
                  {job.status} · {job.stage} · {job.processed} feature observations
                </p>
              ))}
            </>
          )}
        </details>
        <details>
          <summary>Hyperparameters, feature ablation and validation comparison</summary>
          {experiments.error && <p role="alert">{experiments.error.message}</p>}
          <DataTable
            label="Validation experiments"
            rows={candidates}
            rowKey={(row) => row.id}
            columns={[
              { key: 'algorithm', label: 'Detector' },
              { key: 'feature_group', label: 'Feature group' },
              { key: 'seed', label: 'Seed' },
              {
                key: 'configuration',
                label: 'Trees / sample / feature fraction',
                render: (row) =>
                  row.configuration
                    ? `${row.configuration.n_estimators} / ${row.configuration.max_samples} / ${row.configuration.max_features}`
                    : 'Unavailable',
              },
              ...['precision', 'recall', 'f1', 'average_precision', 'threshold'].map((key) => ({
                key,
                label: `Validation ${key.replaceAll('_', ' ')}`,
                render: (row) => number(row.validation[key]),
              })),
              {
                key: 'training_seconds',
                label: 'Training seconds',
                render: (row) => number(row.training_seconds),
              },
            ]}
          />
        </details>
        <details>
          <summary>Validation-only analyst capacity simulator</summary>
          {!candidates.length ? (
            <p>No stored validation scores are available yet.</p>
          ) : (
            <form className="intelligence-filters" onSubmit={simulate}>
              <label>
                Validation candidate
                <select name="candidate_id">
                  {candidates.map((row) => (
                    <option value={row.id} key={row.id}>
                      {row.algorithm} / {row.feature_group} / seed {row.seed}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Normalized decision threshold
                <input
                  type="number"
                  name="threshold"
                  min="0"
                  max="1"
                  step=".01"
                  defaultValue=".95"
                  required
                />
              </label>
              <label>
                Daily analyst capacity
                <input
                  name="daily_capacity"
                  type="number"
                  min="1"
                  max="500"
                  defaultValue="50"
                  required
                />
              </label>
              <button className="button" disabled={busy}>
                Compute validation trade-off
              </button>
            </form>
          )}
          {capacity && (
            <>
              <p>
                {capacity.observations} validation observations · {capacity.alerts} alerts ·{' '}
                {capacity.estimated_review_days} estimated review days.
              </p>
              <DataTable
                label="Actual validation trade-off"
                rows={[capacity]}
                rowKey={() => 'validation'}
                columns={[
                  'threshold',
                  'precision',
                  'recall',
                  'f1',
                  'false_positive',
                  'false_negative',
                  'alerts_per_thousand',
                ].map((key) => ({
                  key,
                  label: key.replaceAll('_', ' '),
                  render: (row) => number(row[key]),
                }))}
              />
            </>
          )}
        </details>
        <details>
          <summary>Locked final evaluation, errors and readiness gates</summary>
          {!report ? (
            <p>
              Final test evaluation is unavailable until validation selection is frozen and the
              protected holdout is evaluated once.
            </p>
          ) : (
            <>
              <p>{report.notice}</p>
              <p>Validation-selected primary candidate: {report.selection.primary_candidate_id}.</p>
              <DataTable
                label="Frozen benchmark partitions"
                rows={Object.entries(report.population).map(([split, values]) => ({
                  split,
                  ...values,
                }))}
                rowKey={(row) => row.split}
                columns={['split', 'observations', 'positive', 'groups'].map((key) => ({
                  key,
                  label: key,
                }))}
              />
              <p>
                Primary promotion gate:{' '}
                {report.primary_result.promotion_gate.passed
                  ? 'Passed for this controlled synthetic benchmark only'
                  : 'Blocked; quality or coverage criteria failed'}
                .
              </p>
              <DataTable
                label="Research promotion checks"
                rows={Object.entries(report.primary_result.promotion_gate.checks || {}).map(
                  ([criterion, passed]) => ({ criterion, passed }),
                )}
                rowKey={(row) => row.criterion}
                columns={[
                  { key: 'criterion', label: 'Criterion' },
                  {
                    key: 'passed',
                    label: 'Result',
                    render: (row) => (row.passed ? 'Passed' : 'Blocked'),
                  },
                ]}
              />
              {report.final_models.map((row) => (
                <details key={row.candidate_id}>
                  <summary>
                    {row.algorithm} / seed {row.seed} · test F1 {number(row.metrics.f1)}
                  </summary>
                  <p>
                    Test precision {number(row.metrics.precision)} · recall{' '}
                    {number(row.metrics.recall)} · AP {number(row.metrics.average_precision)}. Group
                    bootstrap recall interval:{' '}
                    {row.metrics.group_bootstrap_recall_interval?.map(number).join(' – ') ||
                      'Unavailable'}
                    .
                  </p>
                  <EvaluationCurve
                    title={`${row.algorithm} test precision–recall`}
                    points={row.metrics.pr_curve}
                    xLabel="Recall"
                    yLabel="Precision"
                  />
                  <EvaluationCurve
                    title={`${row.algorithm} test ROC`}
                    points={row.metrics.roc_curve}
                    xLabel="False positive rate"
                    yLabel="True positive rate"
                  />
                  {['false_negative', 'false_positive'].map((kind) => (
                    <div key={kind}>
                      <h3>{kind.replaceAll('_', ' ')} evidence</h3>
                      {row.failures[kind].map((failure) => (
                        <p key={failure.entity_id}>
                          <Link to={`/forensics/research-record/${failure.entity_id}`}>
                            {failure.entity_id}
                          </Link>{' '}
                          · {failure.category} · score {number(failure.score)}
                        </p>
                      ))}
                    </div>
                  ))}
                </details>
              ))}
              <p>
                Deterministic reconciliation F1: {number(report.deterministic_rules.f1)} ·
                equal-weight ensemble F1: {number(report.equal_weight_ensemble.f1)} · hybrid F1:{' '}
                {number(report.hybrid_rules_plus_ml.f1)}. Rule detections are not ML predictions.
              </p>
              <p>
                Generalization: {report.generalization.status}. {report.generalization.notice}
              </p>
            </>
          )}
        </details>
      </AsyncState>
    </section>
  );
}
