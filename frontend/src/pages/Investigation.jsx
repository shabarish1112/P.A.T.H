import { useCallback, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';

import { InvestigationAssistant } from '../components/InvestigationAssistant';
import { AsyncState } from '../components/AsyncState';
import { RiskBadge } from '../components/RiskBadge';
import { PageHeader } from '../components/PageHeader';
import { ReviewBadge } from '../components/Badge';
import { REVIEW_STATUSES } from '../constants';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { useApi } from '../hooks/useApi';
import { formatMoney, formatPaymentDate } from '../lib';
import { ExplanationText, SignalEvidence, CRITICAL_HELP } from '../components/PaymentExplanation';
import { api } from '../services/api';

export default function Investigation() {
  const params = useParams();
  const { state: navigation } = useLocation();
  const transactionId = params.transactionId || '';
  const [query] = useSearchParams();
  const selectedRun = query.get('run_id') || '';
  const { user } = useAuth();
  const fetcher = useCallback(
    (signal) =>
      transactionId
        ? api.get(
            `/api/transactions/${encodeURIComponent(transactionId)}${selectedRun ? '?' + new URLSearchParams({ run_id: selectedRun }) : ''}`,
            { signal },
          )
        : Promise.resolve(null),
    [transactionId, selectedRun],
  );
  const state = useApi(fetcher, [transactionId, selectedRun]);

  if (!transactionId)
    return (
      <>
        <PageHeader
          title="Investigation"
          description="Inspect transaction context, model output, and recorded review state."
        />
        <section className="panel">
          <h2>Select a transaction to investigate</h2>
          <p className="panel-description">
            Search for a transaction or select one from a results table.
          </p>
          <p className="workflow-instructions">
            Start with a critical record in the dashboard summary or Anomaly Explorer. Open it to
            compare the payment with its context, then record a review decision if your role allows
            it.
          </p>
          <TransactionLookup />
          <div className="summary-actions">
            <Link className="button subtle" to="/anomalies?risk=Critical">
              Browse critical results
            </Link>
            <Link className="button ghost" to="/transactions">
              Browse transactions
            </Link>
          </div>
        </section>
      </>
    );

  return (
    <AsyncState
      loading={state.loading}
      error={state.error}
      empty={!state.data}
      onRetry={state.retry}
    >
      {state.data ? (
        <>
          {typeof navigation?.fromQueue === 'string' && (
            <Link
              className="record-link"
              to={{ pathname: '/anomalies', search: navigation.fromQueue }}
            >
              Back to review queue
            </Link>
          )}
          {state.data.project_id && (
            <nav aria-label="Source procurement records">
              <Link
                className="button"
                to={`/government/transactions/${encodeURIComponent(state.data.transaction_id)}`}
              >
                Payment and procurement records
              </Link>
              <Link
                className="button"
                to={`/contractors/${encodeURIComponent(state.data.contractor_id)}`}
              >
                Contractor intelligence
              </Link>
            </nav>
          )}
          <PageHeader
            title={state.data.transaction_id}
            identifier
            eyebrow="Transaction investigation"
            description={`${state.data.agency} · ${state.data.scheme}`}
            actions={
              <>
                {state.data.risk ? (
                  state.data.risk === 'Critical' ? (
                    <details className="priority-help">
                      <summary>
                        <RiskBadge risk={state.data.risk} />{' '}
                        <span className="sr-only">Priority help</span>
                      </summary>
                      <p>{CRITICAL_HELP}</p>
                    </details>
                  ) : (
                    <RiskBadge risk={state.data.risk} />
                  )
                ) : (
                  <span className="badge badge-muted">
                    {state.data.analysis_status === 'not_selected'
                      ? 'Outside saved alert list'
                      : 'Not screened'}
                  </span>
                )}
                <ReviewBadge status={state.data.review_status} />
                <strong className="numeric-cell">{formatMoney(state.data.amount_paise)}</strong>
                {['reviewer', 'admin'].includes(user?.role) &&
                  state.data.analysis_status !== 'not_analyzed' && (
                    <a className="button primary" href="#record-review">
                      Record review
                    </a>
                  )}
              </>
            }
          />
          <section className="panel investigation-explanation" aria-labelledby="why-flagged">
            <h2 id="why-flagged">
              {state.data.analysis_status && state.data.analysis_status !== 'selected'
                ? 'Payment comparisons'
                : 'Why this was flagged'}
            </h2>
            {state.data.analysis_status === 'not_selected' ? (
              <p className="panel-description">
                This payment is outside the saved alert list. The comparisons below come from your
                uploaded records; no score or priority was saved for it.
              </p>
            ) : null}
            {state.data.analysis_status === 'not_analyzed' ? (
              <p className="panel-description">
                These are payment comparisons. Run an analysis to select records for review.
              </p>
            ) : null}
            <ExplanationText explanation={state.data.explanation} />
            {state.data.explanation?.tags?.length ? (
              <p className="muted">{state.data.explanation.tags.join(' · ')}</p>
            ) : null}
          </section>
          {state.data.supervised_prediction && (
            <section className="panel">
              <details>
                <summary>Supervised payment signal</summary>
                <p>
                  <strong>{(state.data.supervised_prediction.score * 100).toFixed(1)} / 100</strong>{' '}
                  synthetic pattern score ·{' '}
                  {state.data.supervised_prediction.review_recommended
                    ? 'Review recommended'
                    : 'Below the review threshold'}
                </p>
                <p>
                  Evaluation group: {state.data.supervised_prediction.split}. Train and validation
                  payments were used in development.
                </p>
                <p>{state.data.supervised_prediction.notice}</p>
                {state.data.supervised_prediction.signals?.length > 0 && (
                  <>
                    <h3>Supplied payment context</h3>
                    <ul>
                      {state.data.supervised_prediction.signals.map((signal) => (
                        <li key={signal}>{signal}</li>
                      ))}
                    </ul>
                    <p>
                      These are input comparisons, not proof or a complete explanation of the
                      classifier’s decision.
                    </p>
                  </>
                )}
              </details>
            </section>
          )}
          <div className="investigation-grid">
            <section className="panel">
              <h2>Transaction context</h2>
              <dl className="detail-grid">
                <div>
                  <dt>Amount</dt>
                  <dd>{formatMoney(state.data.amount_paise)}</dd>
                </div>
                <div>
                  <dt>Vendor</dt>
                  <dd>
                    <Link
                      className="record-link"
                      to={`/profiles/vendors?${new URLSearchParams({ name: state.data.vendor })}`}
                    >
                      {state.data.vendor}
                    </Link>
                  </dd>
                </div>
                <div>
                  <dt>District</dt>
                  <dd>{state.data.district}</dd>
                </div>
                <div>
                  <dt>Date</dt>
                  <dd>{formatPaymentDate(state.data.date)}</dd>
                </div>
                <div>
                  <dt>Financial year</dt>
                  <dd>{state.data.path_insight?.fiscal_year || 'Not available'}</dd>
                </div>
                {state.data.rank != null ? (
                  <div>
                    <dt>Review order</dt>
                    <dd>
                      #{state.data.rank}
                      {state.data.total_transactions
                        ? ` of ${state.data.total_transactions.toLocaleString('en-IN')}`
                        : ''}
                    </dd>
                  </div>
                ) : null}
                <div>
                  <dt>Score (technical detail)</dt>
                  <dd>
                    {state.data.anomaly_score?.toFixed(4) ??
                      (state.data.analysis_status === 'not_selected'
                        ? 'Not saved outside the alert list'
                        : 'Not scored')}
                  </dd>
                </div>
                <div>
                  <dt>Current review</dt>
                  <dd>{state.data.review_status || 'Pending Review'}</dd>
                </div>
                <div>
                  <dt>Last review update</dt>
                  <dd>
                    {state.data.review_changed_at
                      ? `Last changed by ${state.data.review_actor_email || 'a reviewer'} at ${new Date(state.data.review_changed_at).toLocaleString('en-IN')}`
                      : 'No review decision has been recorded yet.'}
                  </dd>
                </div>
                {state.data.review_note ? (
                  <div>
                    <dt>Recorded note</dt>
                    <dd>{state.data.review_note}</dd>
                  </div>
                ) : null}
              </dl>
            </section>
            <section className="panel">
              <h2>Payment evidence</h2>
              <p className="panel-description">
                Compare this payment with the uploaded records. These comparisons guide review; they
                do not prove a cause.
              </p>
              {state.data.explanation ? (
                <SignalEvidence signals={state.data.explanation.signals} />
              ) : (
                <p className="muted">No payment evidence is available yet.</p>
              )}
            </section>
            {['reviewer', 'admin'].includes(user?.role) &&
            state.data.analysis_status !== 'not_analyzed' ? (
              <section id="record-review" className="panel span-2 review-panel" tabIndex={-1}>
                <h2>Record your review</h2>
                <p className="review-disclaimer">
                  Model output prioritizes investigation and does not determine wrongdoing.
                </p>
                <ReviewDecisionForm
                  key={`${transactionId}-${selectedRun}-${state.data.review_changed_at || 'new'}`}
                  initialNote={state.data.review_note}
                  transactionId={transactionId}
                  runId={selectedRun || undefined}
                  initialStatus={state.data.review_status}
                  onSaved={state.retry}
                />
              </section>
            ) : null}
          </div>
          <div className="summary-actions profile-tabs">
            <Link
              className="button subtle"
              to={`/profiles/agencies?${new URLSearchParams({ name: state.data.agency })}`}
            >
              Open agency profile
            </Link>
          </div>
          <InvestigationAssistant
            key={`${transactionId}-${state.data.dataset_id}`}
            scope="transaction"
            name={transactionId}
            datasetId={state.data.dataset_id}
          />
        </>
      ) : null}
    </AsyncState>
  );
}

function TransactionLookup() {
  const [id, setId] = useState('');
  const navigate = useNavigate();
  function submit(event) {
    event.preventDefault();
    if (id.trim()) navigate(`/investigation/${encodeURIComponent(id.trim())}`);
  }
  return (
    <form className="transaction-lookup" onSubmit={submit}>
      <label>
        Transaction ID
        <input
          value={id}
          onChange={(event) => setId(event.target.value)}
          maxLength={64}
          required
          placeholder="For example, TX-000001"
        />
      </label>
      <button type="submit" className="button primary">
        Open investigation
      </button>
    </form>
  );
}

function ReviewDecisionForm({ transactionId, runId, initialStatus, initialNote, onSaved }) {
  const { push } = useToast();
  const [status, setStatus] = useState(initialStatus || 'Pending Review');
  const [note, setNote] = useState(initialNote || '');
  const [saving, setSaving] = useState(false);
  async function saveReview(event) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    try {
      await api.put(
        `/api/reviews/${encodeURIComponent(transactionId)}${runId ? '?' + new URLSearchParams({ run_id: runId }) : ''}`,
        { status, note },
      );
      push('Review action recorded in the audit trail.', 'success');
      onSaved();
    } catch (error) {
      push(error.message, 'error');
    } finally {
      setSaving(false);
    }
  }
  return (
    <form className="review-form" onSubmit={saveReview}>
      <label>
        Status
        <select
          aria-label="Status"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
        >
          {REVIEW_STATUSES.map((item) => (
            <option key={item} value={item}>
              {{
                'Confirmed Finding': 'Confirm for investigation',
                'False Alert': 'Mark as explained',
                Escalated: 'Escalate',
                'Pending Review': 'Pending Review',
              }[item] || item}
            </option>
          ))}
        </select>
      </label>
      <p className="field-help">
        Confirm for investigation keeps the record open for follow-up. Mark as explained records a
        supported explanation. Escalate requests further attention.
      </p>
      <label>
        Review note
        <textarea
          value={note}
          maxLength={2000}
          rows="4"
          onChange={(event) => setNote(event.target.value)}
        />
      </label>
      <div className="summary-actions">
        <button type="submit" className="button primary" disabled={saving}>
          {saving ? 'Recording…' : 'Record decision'}
        </button>
        <Link className="button subtle" to="/queue">
          View review history
        </Link>
      </div>
    </form>
  );
}
