import { useEffect, useState } from 'react';

import { api } from '../services/api';

export default function ClassifierEvaluation() {
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api
      .get('/api/models/supervised/evaluation', { signal: controller.signal })
      .then(setResult)
      .catch((failure) => {
        if (failure.name !== 'AbortError') setError('Could not load the classifier evaluation.');
      });
    return () => controller.abort();
  }, [attempt]);

  return (
    <section className="panel">
      <h2>Supervised classifier · synthetic baseline</h2>
      <p className="panel-description">
        Separate from IF, EIF and DIF. Learns labeled payment patterns; it does not establish fraud.
      </p>
      {error ? (
        <div role="alert">
          {error}{' '}
          <button
            type="button"
            className="button"
            onClick={() => {
              setError('');
              setAttempt((value) => value + 1);
            }}
          >
            Retry evaluation
          </button>
        </div>
      ) : !result ? (
        <p role="status">Loading evaluation…</p>
      ) : (
        <>
          <p>{result.notice}</p>
          {result.available ? (
            <>
              <dl className="detail-grid">
                <div>
                  <dt>Held-out test payments</dt>
                  <dd>{result.test.records.toLocaleString()}</dd>
                </div>
                <div>
                  <dt>Precision on synthetic labels</dt>
                  <dd>{(result.test.precision * 100).toFixed(1)}%</dd>
                </div>
                <div>
                  <dt>Recall on synthetic labels</dt>
                  <dd>{(result.test.recall * 100).toFixed(1)}%</dd>
                </div>
                <div>
                  <dt>Missed simulated cases</dt>
                  <dd>{result.test.confusion_matrix.fn}</dd>
                </div>
              </dl>
              <p>
                {result.source === 'active_bundle'
                  ? 'Held-out test results for the active seven-file pack.'
                  : 'These are historical test results, independent of the currently uploaded dataset.'}
              </p>
              <details>
                <summary>Limitations and how to use it</summary>
                <ul>
                  {result.limitations.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
                <p>
                  Import a complete training pack on Datasets to train and score within the
                  application. Single CSV uploads continue to run anomaly screening.
                </p>
              </details>
            </>
          ) : (
            <p>
              No classifier has been trained on this server. Follow docs/SUPERVISED_CLASSIFIER.md to
              train from the labeled synthetic pack.
            </p>
          )}
        </>
      )}
    </section>
  );
}
