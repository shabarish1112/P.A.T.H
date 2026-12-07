import { PageHeader } from '../components/PageHeader';
import { Link, useSearchParams } from 'react-router-dom';
import ClassifierEvaluation from '../components/ClassifierEvaluation';
import AutomaticAnalysis from '../components/AutomaticAnalysis';
import { useEffect, useState } from 'react';

import { MODEL_OPTIONS } from '../constants';
import { useToast } from '../contexts/ToastContext';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';

export default function Control() {
  const { push } = useToast();
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const jobId = params.get('job');
  const [model, setModel] = useState('if');
  const [topK, setTopK] = useState(50);
  const [trees, setTrees] = useState(200);
  const [includeUmap, setIncludeUmap] = useState(false);
  const [job, setJob] = useState(null);
  const [running, setRunning] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    if (!jobId || job?.job_id === jobId) return undefined;
    const controller = new AbortController();
    api
      .get(`/api/models/jobs/${encodeURIComponent(jobId)}`, { signal: controller.signal })
      .then((next) => {
        if (controller.signal.aborted) return;
        setJob(next);
        setRunning(!['completed', 'failed'].includes(next.status));
      })
      .catch((error) => {
        if (!controller.signal.aborted) push(error.message, 'error');
      });
    return () => controller.abort();
  }, [jobId, job?.job_id, push]);

  async function cancel() {
    setCancelling(true);
    try {
      const next = await api.post(`/api/models/jobs/${encodeURIComponent(job.job_id)}/cancel`, {});
      setJob(next);
      setRunning(!['completed', 'failed'].includes(next.status));
      push(
        next.status === 'failed'
          ? next.message
          : 'Cancellation requested; waiting for a safe checkpoint.',
        'success',
      );
    } catch (error) {
      push(error.message, 'error');
    } finally {
      setCancelling(false);
    }
  }

  useEffect(() => {
    if (!job?.job_id || ['completed', 'failed'].includes(job.status)) return undefined;
    const controller = new AbortController();
    let timer;
    async function poll() {
      try {
        const next = await api.get(`/api/models/jobs/${encodeURIComponent(job.job_id)}`, {
          signal: controller.signal,
        });
        if (controller.signal.aborted) return;
        setJob(next);
        if (next.status === 'completed') {
          setRunning(false);
          push('Model run completed.', 'success');
        }
        if (next.status === 'failed') {
          setRunning(false);
          push(next.message || 'Model run failed.', 'error');
        }
      } catch (error) {
        if (!controller.signal.aborted) push(error.message, 'error');
      }
      if (!controller.signal.aborted) timer = window.setTimeout(poll, 1200);
    }
    timer = window.setTimeout(poll, 1200);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [job?.job_id, job?.status, push]);

  async function run(event) {
    event.preventDefault();
    setRunning(true);
    try {
      const next = await api.post(
        '/api/models/run',
        {
          model,
          top_k: Number(topK),
          n_estimators: Number(trees),
          random_state: 42,
          include_umap: includeUmap,
        },
        { timeoutMs: 120000 },
      );
      setJob(next);
      setParams({ job: next.job_id });
    } catch (error) {
      setRunning(false);
      push(error.message, 'error');
    }
  }

  return (
    <>
      <PageHeader
        title="ML Anomaly Control Center"
        description="Uploads queue IF, EIF-lite and DIF-lite for the persistent local worker. Hosted training requires separate worker infrastructure."
        eyebrow="Model orchestration"
      />
      <AutomaticAnalysis />
      <section className="panel">
        <h2>Historical forensic research</h2>
        <p>
          Train faithful IF, hyperplane EIF and random-representation DIF with chronological
          evaluation, a versioned registry and persisted evidence-backed alerts. Existing automatic
          screening uses its original lite adapters.
        </p>
        <Link className="button" to="/forensics/lab">
          Open forensic model laboratory
        </Link>
      </section>
      <details>
        <summary className="button">Advanced manual model controls</summary>
        <div className="dashboard-grid">
          <section className="panel">
            <h2>Run configuration</h2>
            <p className="panel-description">Choose the screening model and alert budget.</p>
            <form className="control-grid" onSubmit={run}>
              <label>
                Model
                <select
                  aria-label="Model"
                  aria-describedby="model-help"
                  value={model}
                  onChange={(event) => setModel(event.target.value)}
                >
                  {MODEL_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                <span id="model-help" className="field-help">
                  Algorithm used to rank unusual transactions.
                </span>
              </label>
              <label>
                Alert budget (Top-K)
                <input
                  type="number"
                  min="1"
                  max="5000"
                  aria-label="Alert budget (Top-K)"
                  aria-describedby="budget-help"
                  value={topK}
                  onChange={(event) => setTopK(event.target.value)}
                />
                <span id="budget-help" className="field-help">
                  Maximum number of alerts returned for review.
                </span>
              </label>
              <label>
                Trees
                <input
                  type="number"
                  min="50"
                  max="1000"
                  aria-label="Trees"
                  aria-describedby="trees-help"
                  value={trees}
                  onChange={(event) => setTrees(event.target.value)}
                />
                <span id="trees-help" className="field-help">
                  Model complexity: 50–1,000 trees.
                </span>
              </label>
              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={includeUmap}
                  onChange={(event) => setIncludeUmap(event.target.checked)}
                />{' '}
                Generate optional UMAP sample
              </label>
              <button type="submit" className="button primary" disabled={running}>
                {running ? 'Run in progress…' : 'Run model'}
              </button>
            </form>
          </section>
          <section className="panel">
            <h2>Run status</h2>
            {job ? (
              <div className="job-progress" aria-live="polite">
                <div>
                  <strong>{job.status}</strong>
                  <span>{job.message}</span>
                </div>
                <progress aria-label="Model run progress" value={job.progress} max="100">
                  {job.progress}%
                </progress>
                <span>{job.progress}%</span>
                <span className="field-help">
                  Job: {job.job_id}. This link restores progress after refreshing.
                </span>
                {user?.role === 'admin' && ['queued', 'running'].includes(job.status) && (
                  <button
                    type="button"
                    className="button subtle"
                    disabled={cancelling}
                    onClick={cancel}
                  >
                    {cancelling ? 'Requesting cancellation…' : 'Cancel analysis'}
                  </button>
                )}
              </div>
            ) : (
              <div className="async-state">No run has been started in this session.</div>
            )}
          </section>
        </div>
      </details>
      <ClassifierEvaluation />
    </>
  );
}
