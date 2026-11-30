import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';

export function InvestigationAssistant({ scope, name, datasetId }) {
  const [answer, setAnswer] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const request = useRef(null);
  useEffect(() => () => request.current?.abort(), []);
  async function ask(focus) {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError('');
    setAnswer(null);
    try {
      const result = await api.post(
        '/api/assistant/explain',
        {
          scope,
          name,
          dataset_id: datasetId,
          focus,
        },
        { signal: controller.signal, timeoutMs: 65000 },
      );
      if (!controller.signal.aborted) setAnswer(result);
    } catch (failure) {
      if (!controller.signal.aborted)
        setError(failure.message || 'Unable to load guidance. Try again.');
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return (
    <section className="panel assistant-panel" aria-labelledby={`assistant-${scope}`}>
      <h2 id={`assistant-${scope}`}>Investigation assistant</h2>
      <p className="panel-description">
        Explore verified evidence and suggested checks. This guide does not determine wrongdoing or
        calculate a fraud probability.
      </p>
      <div className="summary-actions">
        {[
          ['overview', 'Explain key evidence'],
          ['history', 'Explain payment history'],
          ['checks', 'What should I check?'],
        ].map(([focus, label]) => (
          <button
            key={focus}
            className="button subtle"
            disabled={busy}
            onClick={() => ask(focus)}
            type="button"
          >
            {label}
          </button>
        ))}
      </div>
      {busy ? <p role="status">Preparing evidence guidance…</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {answer ? (
        <div aria-live="polite" className="assistant-answer">
          <p className="field-help">{answer.notice}</p>
          <h3>
            {answer.mode === 'ollama'
              ? 'Ollama-assisted evidence selection'
              : 'Verified evidence guide'}
          </h3>
          <ul>
            {answer.facts.map((fact) => (
              <li key={fact.id}>
                <p>{fact.text}</p>
                {fact.transaction_id ? (
                  <Link
                    className="record-link"
                    to={`/investigation/${encodeURIComponent(fact.transaction_id)}`}
                  >
                    Open {fact.transaction_id}
                  </Link>
                ) : null}
                <small className="muted">
                  Source: active dataset{fact.transaction_id ? ` · ${fact.transaction_id}` : ''}
                </small>
              </li>
            ))}
          </ul>
          <h3>Suggested checks</h3>
          {answer.checks.length ? (
            <ul>
              {answer.checks.map((check) => (
                <li key={check}>{check}</li>
              ))}
            </ul>
          ) : (
            <p>No additional check was selected. Use the evidence above.</p>
          )}
        </div>
      ) : null}
    </section>
  );
}
