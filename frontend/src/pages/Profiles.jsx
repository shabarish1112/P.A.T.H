import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useParams, useSearchParams } from 'react-router-dom';
import { AsyncState } from '../components/AsyncState';
import { DataTable } from '../components/DataTable';
import { InvestigationAssistant } from '../components/InvestigationAssistant';
import { PageHeader } from '../components/PageHeader';
import { RiskBadge } from '../components/RiskBadge';
import { useApi } from '../hooks/useApi';
import { useDebouncedValue } from '../hooks/useDebouncedValue';
import { formatMoney, formatNumber, formatPaymentDate } from '../lib';
import { api } from '../services/api';

export default function Profiles() {
  const { kind = 'vendors' } = useParams();
  const [params] = useSearchParams();
  const name = params.get('name') || '';
  const [search, setSearch] = useState('');
  const [cursor, setCursor] = useState('');
  const query = useDebouncedValue(search, 300);
  const listFetcher = useCallback(
    (signal) =>
      api.get(`/api/profiles/${kind}?${new URLSearchParams({ q: query, cursor, limit: '50' })}`, {
        signal,
      }),
    [kind, query, cursor],
  );
  const detailFetcher = useCallback(
    (signal) =>
      name
        ? api.get(`/api/profiles/${kind}/detail?${new URLSearchParams({ name })}`, { signal })
        : Promise.resolve(null),
    [kind, name],
  );
  const list = useApi(listFetcher, [kind, query, cursor]);
  const detail = useApi(detailFetcher, [kind, name]);
  if (!['vendors', 'agencies'].includes(kind)) return <Navigate to="/profiles/vendors" replace />;
  const columns = [
    {
      key: 'name',
      label: kind === 'vendors' ? 'Vendor' : 'Agency',
      render: (row) => (
        <Link
          className="record-link"
          to={`/profiles/${kind}?${new URLSearchParams({ name: row.name })}`}
        >
          {row.name}
        </Link>
      ),
    },
    {
      key: 'transaction_count',
      label: 'Payments',
      align: 'right',
      render: (row) => formatNumber(row.transaction_count),
    },
    {
      key: 'total_paise',
      label: 'Total paid',
      align: 'right',
      render: (row) => formatMoney(row.total_paise),
    },
    {
      key: 'last_payment',
      label: 'Latest payment',
      render: (row) => formatPaymentDate(row.last_payment),
    },
  ];
  return (
    <>
      <PageHeader
        title="Vendor & agency profiles"
        eyebrow="Payment history and review context"
        description="Understand the records behind each organization. Profile statistics are not a fraud prediction."
      />
      <nav className="summary-actions profile-tabs" aria-label="Profile type">
        {['vendors', 'agencies'].map((value) => (
          <Link
            key={value}
            className={`button ${value === kind ? 'primary' : 'subtle'}`}
            aria-current={value === kind ? 'page' : undefined}
            onClick={() => {
              setSearch('');
              setCursor('');
            }}
            to={`/profiles/${value}`}
          >
            {value === 'vendors' ? 'Vendors' : 'Agencies'}
          </Link>
        ))}
      </nav>
      <details className="profile-directory" open={!name} key={`${kind}-${name}`}>
        <summary>
          {name ? `Choose another ${kind === 'vendors' ? 'vendor' : 'agency'}` : 'Browse profiles'}
        </summary>
        <section className="panel">
          <h2>{kind === 'vendors' ? 'Vendors in this dataset' : 'Agencies in this dataset'}</h2>
          <div className="toolbar">
            <label>
              Find a {kind === 'vendors' ? 'vendor' : 'agency'}
              <input
                value={search}
                maxLength={160}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setCursor('');
                }}
                placeholder="Search by name"
              />
            </label>
          </div>
          <AsyncState
            loading={list.loading}
            error={list.error}
            empty={!list.data?.items?.length}
            emptyMessage="No matching profiles. Upload a dataset or try another name."
            onRetry={list.retry}
          >
            <DataTable
              label="Entity profiles"
              columns={columns}
              rows={list.data?.items || []}
              rowKey={(row) => row.name}
            />
          </AsyncState>
          <div className="summary-actions">
            <button
              className="button subtle"
              disabled={!cursor}
              onClick={() => setCursor('')}
              type="button"
            >
              First page
            </button>
            <button
              className="button subtle"
              disabled={!list.data?.next_cursor}
              onClick={() => setCursor(list.data.next_cursor)}
              type="button"
            >
              Next page
            </button>
          </div>
        </section>
      </details>
      {name ? (
        <AsyncState
          loading={detail.loading}
          error={detail.error}
          empty={!detail.data}
          onRetry={detail.retry}
        >
          {detail.data ? <ProfileDetail key={detail.data.entity_id} profile={detail.data} /> : null}
        </AsyncState>
      ) : (
        <section className="panel">
          <h2>Select a profile</h2>
          <p className="muted">
            Choose a vendor or agency above to view its payments, saved alerts and investigation
            guidance.
          </p>
        </section>
      )}
    </>
  );
}

function ProfileDetail({ profile }) {
  const { summary } = profile;
  const title = useRef(null);
  useEffect(() => {
    title.current?.focus();
  }, []);
  const payments = (items, label, risk = false) => (
    <DataTable
      label={label}
      rows={items}
      rowKey={(row) => row.transaction_id}
      columns={[
        {
          key: 'transaction_id',
          label: 'Transaction',
          render: (row) => (
            <Link
              className="record-link"
              to={`/investigation/${encodeURIComponent(row.transaction_id)}`}
            >
              {row.transaction_id}
            </Link>
          ),
        },
        {
          key: 'amount_paise',
          label: 'Amount',
          align: 'right',
          render: (row) => formatMoney(row.amount_paise),
        },
        ...(risk
          ? [{ key: 'risk', label: 'Priority', render: (row) => <RiskBadge risk={row.risk} /> }]
          : [{ key: 'date', label: 'Date', render: (row) => formatPaymentDate(row.date) }]),
      ]}
    />
  );
  return (
    <>
      <section className="panel">
        <h2 ref={title} tabIndex={-1}>
          {summary.name}
        </h2>
        <p className="field-help">{profile.scope_note}</p>
        <dl className="profile-metrics">
          <div>
            <dt>Payments</dt>
            <dd>{formatNumber(summary.transaction_count)}</dd>
          </div>
          <div>
            <dt>Total paid</dt>
            <dd>{formatMoney(summary.total_paise)}</dd>
          </div>
          <div>
            <dt>Average payment</dt>
            <dd>{formatMoney(summary.average_paise)}</dd>
          </div>
          <div>
            <dt>Saved alerts</dt>
            <dd>{profile.run_id ? profile.selected_alerts : 'Run analysis first'}</dd>
          </div>
          <div>
            <dt>Saved-alert rate</dt>
            <dd>
              {profile.selected_alert_rate == null
                ? 'Not available'
                : `${profile.selected_alert_rate}%`}
            </dd>
          </div>
          <div>
            <dt>Recorded period</dt>
            <dd>
              {formatPaymentDate(summary.first_payment)} – {formatPaymentDate(summary.last_payment)}
            </dd>
          </div>
        </dl>
      </section>
      {profile.master && (
        <section className="panel">
          <h2>Master record and supervised payment signals</h2>
          <dl className="detail-grid">
            <div>
              <dt>Entity ID</dt>
              <dd>{profile.master.vendor_id || profile.master.agency_id}</dd>
            </div>
            <div>
              <dt>Sector</dt>
              <dd>{profile.master.sector}</dd>
            </div>
            <div>
              <dt>Payments recommended for review</dt>
              <dd>
                {profile.prediction_summary?.review_count || 0} of{' '}
                {profile.prediction_summary?.payment_count || 0}
              </dd>
            </div>
            <div>
              <dt>Highest synthetic payment score</dt>
              <dd>{((profile.prediction_summary?.max_score || 0) * 100).toFixed(1)} / 100</dd>
            </div>
          </dl>
          <p>{profile.prediction_summary?.notice}</p>
          <p>
            This includes development and test payments. Master records and entity labels do not
            establish that an entity committed wrongdoing.
          </p>
        </section>
      )}
      <div className="profile-detail-grid">
        <section className="panel">
          <h2>Monthly payment history</h2>
          <DataTable
            label="Monthly payments"
            rows={profile.history}
            rowKey={(row) => row.month}
            columns={[
              { key: 'month', label: 'Month' },
              { key: 'count', label: 'Payments', align: 'right' },
              {
                key: 'total_paise',
                label: 'Total paid',
                align: 'right',
                render: (row) => formatMoney(row.total_paise),
              },
            ]}
          />
        </section>
        <section className="panel">
          <h2>Recent payments</h2>
          {payments(profile.recent_payments, 'Recent profile payments')}
        </section>
      </div>
      <section className="panel">
        <h2>Saved alerts to investigate</h2>
        {profile.alerts.length ? (
          payments(profile.alerts, 'Profile alerts', true)
        ) : (
          <p className="muted">
            {profile.run_id
              ? 'No saved alerts for this profile. This does not confirm that every payment is explained.'
              : 'Run an analysis to see selected alerts for this profile.'}
          </p>
        )}
      </section>
      <InvestigationAssistant
        scope={profile.kind}
        name={summary.name}
        datasetId={profile.dataset_id}
      />
    </>
  );
}
