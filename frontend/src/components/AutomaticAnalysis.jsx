import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';

export default function AutomaticAnalysis({ onComplete }) {
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [retrying, setRetrying] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const announced = useRef('');
  useEffect(() => {
    const controller = new AbortController();
    let timer;
    async function poll() {
      try {
        const next = await api.get('/api/models/automatic', { signal: controller.signal });
        if (controller.signal.aborted) return;
        setJob(next);
        setError('');
        setLoading(false);
        if (next?.status === 'completed' && announced.current !== next.job_id) {
          announced.current = next.job_id;
          onComplete?.();
        }
        if (next && ['queued', 'running'].includes(next.status))
          timer = window.setTimeout(poll, 1500);
      } catch (failure) {
        if (!controller.signal.aborted) {
          setError(failure.message);
          setLoading(false);
        }
      }
    }
    poll();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [attempt, onComplete]);

  async function retry() {
    setRetrying(true);
    setError('');
    try {
      const next = await api.post('/api/models/automatic', null);
      setJob(next);
      setAttempt((value) => value + 1);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setRetrying(false);
    }
  }
  return (
    <section className="panel" aria-labelledby="automatic-analysis-title">
      <h2 id="automatic-analysis-title">Automatic ML analysis</h2>
      <p>
        Uploads queue IF, EIF-lite and DIF-lite for the persistent local worker. P.A.T.H. uses IF as
        the default dashboard result and keeps all three analyses separately. Training is
        unavailable on the hosted website until separate worker infrastructure is configured.
      </p>
      {loading ? (
        <p role="status">Checking analysis status…</p>
      ) : job ? (
        <div className="job-progress" aria-live="polite">
          <p>
            <strong>{job.status}</strong> · {job.message}
          </p>
          <progress aria-label="Automatic analysis progress" value={job.progress} max="100">
            {job.progress}%
          </progress>
          <p>
            {Object.keys(job.model_runs || {})
              .map((model) => `${model.toUpperCase()} complete`)
              .join(' · ')}
          </p>
          {job.status === 'completed' && (
            <Link className="record-link" to="/">
              View dashboard results
            </Link>
          )}
          {job.status === 'failed' && (
            <button type="button" className="button" disabled={retrying} onClick={retry}>
              {retrying ? 'Queuing…' : 'Retry automatic analysis'}
            </button>
          )}
        </div>
      ) : (
        <p>Upload a dataset to start automatic analysis. No model selection is needed.</p>
      )}
      {error && (
        <div role="alert">
          Could not load or start analysis: {error}{' '}
          <button type="button" className="button" onClick={() => setAttempt((value) => value + 1)}>
            Refresh analysis status
          </button>
        </div>
      )}
    </section>
  );
}
