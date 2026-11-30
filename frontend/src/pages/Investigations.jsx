import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { AsyncState } from '../components/AsyncState';
import { PageHeader } from '../components/PageHeader';
import { DataTable } from '../components/DataTable';
import { RelationshipDiagram } from '../components/ForensicVisuals';
import { useApi } from '../hooks/useApi';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { formatMoney } from '../lib';

const root = '/api/v1/investigations';
const label = (value) => value.replaceAll('_', ' ');
const tabs = [
  ['Overview', 'overview'],
  ['Related entities', 'entities'],
  ['Financial evidence', 'evidence'],
  ['Transaction analysis', 'transactions'],
  ['Contractor intelligence', 'contractors'],
  ['Projects and contracts', 'projects'],
  ['Agency relationships', 'agencies'],
  ['Relationship graph', 'graph'],
  ['Documents and custody', 'documents'],
  ['Investigation notes', 'notes'],
  ['Assigned tasks', 'tasks'],
  ['Simulated responses', 'responses'],
  ['Findings', 'findings'],
  ['Supervisory review', 'review'],
  ['Financial recovery', 'recoveries'],
  ['Historical timeline', 'timeline'],
];
const categories = [
  'financial_discrepancy',
  'duplicate_payment',
  'invoice_inconsistency',
  'procurement_inconsistency',
  'contractor_eligibility',
  'contract_execution',
  'budget_inconsistency',
  'project_measurement',
  'compliance_observation',
  'approval_authority',
  'unusual_expenditure',
  'relationship_observation',
  'multi_entity',
  'manual_audit_referral',
  'other_documented',
];
const sourceKinds = [
  'transactions',
  'invoices',
  'payments',
  'allocations',
  'contractors',
  'agencies',
  'departments',
  'projects',
  'contracts',
  'tenders',
  'bids',
  'credentials',
  'financials',
  'measurements',
  'inspections',
  'documents',
  'persons',
  'ownership',
  'exceptions',
  'rule_observations',
  'alerts',
  'features',
];
const actions = {
  overview: ['transition', 'assign', 'exposure', 'link_case'],
  entities: ['entity'],
  evidence: ['evidence', 'evidence_event', 'exposure'],
  transactions: ['evidence'],
  contractors: ['entity'],
  projects: ['entity'],
  agencies: ['entity'],
  graph: ['graph_view', 'evidence'],
  documents: ['evidence', 'evidence_event'],
  notes: ['note'],
  tasks: ['task', 'task_status'],
  responses: ['response_request', 'response', 'response_review'],
  findings: ['finding'],
  review: ['finding_review', 'transition'],
  recoveries: ['recovery', 'settlement', 'recovery_adjustment'],
};
const abilities = {
  assign: 'assign',
  evidence: 'evidence',
  evidence_event: 'evidence',
  entity: 'evidence',
  response: 'response',
  finding_review: 'review',
  recovery: 'recovery',
  settlement: 'recovery',
  recovery_adjustment: 'recovery',
  exposure: 'financial',
};

function SourceLink({ source }) {
  if (['rule_observations', 'exceptions', 'features'].includes(source.kind)) {
    return (
      <span>
        {label(source.kind)}: <code>{source.id}</code> (collected record below)
      </span>
    );
  }
  if (source.kind === 'alerts')
    return <Link to={`/forensics/alerts/${source.id}`}>Research alert: {source.id}</Link>;
  const path = ['contractors', 'agencies', 'departments', 'projects'].includes(source.kind)
    ? `/${source.kind}/${source.id}`
    : source.kind === 'transactions'
      ? `/intelligence/document-chain/${source.id}`
      : source.kind === 'documents'
        ? `/documents/${source.id}`
        : `/government/${source.kind}/${source.id}`;
  return (
    <Link to={path}>
      {label(source.kind)}: {source.id}
    </Link>
  );
}

function Value({ name, value }) {
  if (value == null) return <span className="muted">Not recorded</span>;
  if (name.endsWith('_paise') && typeof value === 'number') return formatMoney(value);
  if (Array.isArray(value))
    return value.length ? (
      <ul>
        {value.map((item, i) => (
          <li key={item.id || i}>
            <Value name="item" value={item} />
          </li>
        ))}
      </ul>
    ) : (
      'None recorded'
    );
  if (typeof value === 'object')
    return (
      <dl className="lifecycle-evidence">
        {Object.entries(value).map(([key, item]) => (
          <div key={key}>
            <dt>{label(key)}</dt>
            <dd>
              <Value name={key} value={item} />
            </dd>
          </div>
        ))}
      </dl>
    );
  return String(value);
}

function CaseForm({ row, tab, access, onSubmit, busy }) {
  const available = (actions[tab] || []).filter((action) =>
    action === 'task_status'
      ? row.capabilities.length > 0
      : row.capabilities.includes(abilities[action] || 'work'),
  );
  const [choice, setChoice] = useState('');
  const action = available.includes(choice) ? choice : available[0];
  if (!action)
    return <p className="muted">Your current specialty has read access to this section.</p>;
  const field = (name, title, type = 'text', required = true) => (
    <label>
      {title}
      <input
        name={name}
        type={type}
        required={required}
        min={type === 'number' ? '0' : undefined}
        step={type === 'number' ? '1' : undefined}
      />
    </label>
  );
  const select = (name, title, options) => (
    <label>
      {title}
      <select name={name} aria-label={title}>
        {options.map((option) => (
          <option key={option.value || option} value={option.value || option}>
            {option.label || label(option)}
          </option>
        ))}
      </select>
    </label>
  );
  const members = access?.members || [];
  return (
    <section className="panel">
      <h2>Record investigation action</h2>
      <p>
        Each submission creates an immutable revision. Evidence IDs and record IDs are shown in
        their sections.
      </p>
      <label>
        Action
        <select aria-label="Action" value={action} onChange={(e) => setChoice(e.target.value)}>
          {available.map((item) => (
            <option key={item} value={item}>
              {label(item)}
            </option>
          ))}
        </select>
      </label>
      <form
        key={action}
        className="investigation-form"
        onSubmit={(event) => onSubmit(event, action)}
      >
        {action === 'transition' && select('status', 'Next lifecycle stage', row.transitions)}
        {action === 'assign' && (
          <>
            {select(
              'user_id',
              'Assigned investigator',
              members
                .filter((m) => m.roles.includes('senior_investigator'))
                .map((m) => ({ value: m.id, label: m.email })),
            )}
            {select(
              'supervisor_id',
              'Supervising officer',
              members
                .filter((m) => m.roles.includes('director'))
                .map((m) => ({ value: m.id, label: m.email })),
            )}
          </>
        )}
        {['evidence', 'entity', 'settlement'].includes(action) && (
          <>
            {select(
              'source_kind',
              'Source type',
              action === 'settlement' ? ['transactions'] : sourceKinds,
            )}
            {field('source_id', 'Source record ID')}
          </>
        )}
        {[
          'evidence_event',
          'task_status',
          'response',
          'response_review',
          'finding_review',
          'recovery',
          'settlement',
          'recovery_adjustment',
          'link_case',
        ].includes(action) &&
          field(
            'item_id',
            action === 'link_case'
              ? 'Related case ID'
              : action === 'recovery'
                ? 'Approved finding ID'
                : 'Existing record ID',
          )}
        {action === 'entity' &&
          select('relation', 'Relationship to case', [
            'context',
            'subject',
            'supporting',
            'contradictory',
          ])}
        {action === 'evidence_event' &&
          select('status', 'Custody event', [
            'verified',
            'accessed',
            'transferred',
            'exported',
            'archived',
          ])}
        {action === 'task' && (
          <>
            {field('title', 'Task title')}
            {select(
              'user_id',
              'Task assignee',
              members.map((m) => ({ value: m.id, label: m.email })),
            )}
          </>
        )}
        {['task', 'response_request', 'recovery'].includes(action) &&
          field('due_date', 'Due date', 'date', action !== 'recovery')}
        {action === 'task_status' &&
          select('status', 'Task status', [
            'in_progress',
            'blocked',
            'awaiting_response',
            'completed',
            'cancelled',
          ])}
        {action === 'response_review' &&
          select('status', 'Response assessment', [
            'sufficient',
            'insufficient',
            'clarification_requested',
          ])}
        {action === 'finding_review' &&
          select('status', 'Supervisory assessment', ['approved', 'returned', 'rejected'])}
        {action === 'finding' && (
          <>
            {field(
              'financial_key',
              'Canonical financial source key, kind:ID (required for financial impact)',
              'text',
              false,
            )}
            {select('status', 'Finding outcome', [
              'accounting_inconsistency',
              'compliance_issue',
              'legitimate_activity',
              'insufficient_evidence',
              'data_quality',
              'further_review',
              'no_adverse',
            ])}
            {field('item_id', 'Previous finding ID for a revision', 'text', false)}
            {field('policy', 'Applicable policy or financial rule')}
            {field('limitations', 'Evidence limitations')}
            {field('explanation', 'Contractor or agency explanation', 'text', false)}
            {field('recommendation', 'Recommended corrective action', 'text', false)}
            {field(
              'contradictory_evidence',
              'Contradictory evidence IDs, comma-separated',
              'text',
              false,
            )}
          </>
        )}
        {action === 'recovery_adjustment' && field('finding_id', 'Updated approved finding ID')}
        {['exposure', 'finding', 'recovery', 'recovery_adjustment'].includes(action) &&
          field(
            'amount_paise',
            'Amount in integer paise (₹1 = 100 paise)',
            'number',
            action !== 'finding',
          )}
        {action === 'exposure' && (
          <>
            {select('exposure_kind', 'Financial measure', ['estimated', 'under_investigation'])}
            {field(
              'financial_key',
              'Shared financial source key (use the same key across related cases)',
            )}
          </>
        )}
        {['note', 'evidence'].includes(action) &&
          select('classification', 'Access classification', ['internal', 'restricted'])}
        {['entity', 'exposure', 'finding', 'task', 'note', 'response', 'response_request'].includes(
          action,
        ) &&
          field(
            'evidence_ids',
            'Supporting evidence IDs, comma-separated',
            'text',
            ['entity', 'exposure', 'finding'].includes(action),
          )}
        {action === 'graph_view' && (
          <>
            {field('as_of', 'Relationship date', 'date')}
            {field('relationship_types', 'Relationship types, comma-separated', 'text', false)}
            {field('hidden_nodes', 'Collapsed node IDs, comma-separated', 'text', false)}
          </>
        )}
        <label>
          Reason or observation
          <textarea name="reason" minLength="10" maxLength="4000" required />
        </label>
        <button
          className="button"
          disabled={busy || (action === 'transition' && !row.transitions.length)}
        >
          {busy ? 'Recording…' : 'Save immutable revision'}
        </button>
      </form>
    </section>
  );
}

function CaseGraph({ identity, entities }) {
  const [query, setQuery] = useState(null);
  const [hidden, setHidden] = useState([]);
  const load = useCallback(
    (signal) =>
      query ? api.get(`${root}/${identity}/graph?${query}`, { signal }) : Promise.resolve(null),
    [identity, query],
  );
  const state = useApi(load, [identity, query]);
  function inspect(event) {
    event.preventDefault();
    setQuery(new URLSearchParams(new FormData(event.currentTarget)).toString());
    setHidden([]);
  }
  return (
    <section className="panel">
      <h2>Stored relationship investigation</h2>
      <p>
        Expand a related contractor. A common owner or business link does not establish wrongdoing.
      </p>
      <form className="intelligence-filters" onSubmit={inspect}>
        <label>
          Contractor
          <select name="contractor" required>
            {entities
              .filter((e) => e.kind === 'contractors')
              .map((e, i) => (
                <option key={`${e.id}-${i}`} value={e.id}>
                  {e.id}
                </option>
              ))}
          </select>
        </label>
        <label>
          Historical graph date
          <input name="as_of" type="date" defaultValue="2026-11-26" required />
        </label>
        <label>
          Relationship filter
          <input name="relationship" placeholder="Leave blank for all stored types" />
        </label>
        <button className="button">Expand stored relationships</button>
      </form>
      <AsyncState loading={state.loading} error={state.error} onRetry={state.retry}>
        {state.data && (
          <>
            <p>{state.data.notice}</p>
            <RelationshipDiagram
              nodes={state.data.nodes.filter((n) => !hidden.includes(n.id))}
              edges={state.data.edges.filter(
                (e) => !hidden.includes(e.source) && !hidden.includes(e.target),
              )}
            />
            <div className="heading-actions">
              {state.data.nodes.map((node) => (
                <button
                  className="button subtle"
                  key={node.id}
                  onClick={() =>
                    setHidden((items) =>
                      items.includes(node.id)
                        ? items.filter((id) => id !== node.id)
                        : [...items, node.id],
                    )
                  }
                >
                  {hidden.includes(node.id) ? 'Expand' : 'Collapse'} {node.entity_id}
                </button>
              ))}
            </div>
            <DataTable
              label="Case relationship supporting records"
              rows={state.data.edges}
              rowKey={(e) => `${e.source}-${e.target}-${e.evidence.id}`}
              columns={[
                { key: 'source', label: 'From' },
                { key: 'relationship', label: 'Stored relationship' },
                { key: 'target', label: 'To' },
                { key: 'effective_from', label: 'Effective date' },
                {
                  key: 'evidence',
                  label: 'Supporting source',
                  render: (edge) => <SourceLink source={edge.evidence} />,
                },
              ]}
            />
            <p>
              Attach a supporting source through the evidence action below. Expanding the graph does
              not add case subjects.
            </p>
          </>
        )}
      </AsyncState>
    </section>
  );
}

export default function Investigations() {
  const { identity } = useParams();
  return <InvestigationWorkspace key={identity || 'registry'} />;
}

function InvestigationWorkspace() {
  const { identity } = useParams();
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [message, setMessage] = useState('');
  const [reportType, setReportType] = useState('preliminary');
  const [custodyOpen, setCustodyOpen] = useState(false);
  const [observationChannel, setObservationChannel] = useState('financial_rule');
  const [referral, setReferral] = useState(() =>
    params.get('source_id')
      ? {
          kind: params.get('source_kind'),
          id: params.get('source_id'),
          initiation_source:
            params.get('source_kind') === 'exceptions' ? 'reconciliation' : 'experimental_research',
        }
      : null,
  );
  const tab = params.get('tab') || 'overview';
  const query = new URLSearchParams([...params].filter(([key]) => key !== 'tab')).toString();
  const load = useCallback(
    (signal) =>
      api.get(
        `${root}${identity ? `/${identity}` : ''}?${identity ? new URLSearchParams([...params].filter(([k]) => k === 'as_of')) : query}`,
        { signal },
      ),
    [identity, query, params],
  );
  const state = useApi(load, [identity, query]);
  const loadAccess = useCallback((signal) => api.get(root + '/access', { signal }), []);
  const access = useApi(loadAccess, []);
  const partName =
    {
      overview: 'entities',
      graph: 'entities',
      transactions: 'evidence',
      contractors: 'entities',
      projects: 'entities',
      agencies: 'entities',
      documents: 'evidence',
      review: 'findings',
    }[tab] || tab;
  const loadPart = useCallback(
    (signal) =>
      identity
        ? api.get(
            `${root}/${identity}/parts/${partName}?${new URLSearchParams({ offset: params.get('offset') || '0', ...(params.get('as_of') ? { as_of: params.get('as_of') } : {}) })}`,
            { signal },
          )
        : Promise.resolve(null),
    [identity, partName, params],
  );
  const part = useApi(loadPart, [identity, partName, params.get('offset'), params.get('as_of')]);
  const loadCustody = useCallback(
    (signal) =>
      identity && custodyOpen
        ? api.get(`${root}/${identity}/parts/custody`, { signal })
        : Promise.resolve(null),
    [identity, custodyOpen],
  );
  const custody = useApi(loadCustody, [identity, custodyOpen]);
  const loadObservations = useCallback(
    (signal) =>
      !identity && access.data?.capabilities?.includes('create')
        ? api.get(`${root}/observations?channel=${observationChannel}`, { signal })
        : Promise.resolve(null),
    [identity, access.data, observationChannel],
  );
  const observations = useApi(loadObservations, [identity, access.data, observationChannel]);
  const loadJobs = useCallback(
    (signal) =>
      !identity && user?.role === 'admin'
        ? api.get(root + '/national-jobs', { signal })
        : Promise.resolve(null),
    [identity, user?.role],
  );
  const jobs = useApi(loadJobs, [identity, user?.role]);
  const loadHybrid = useCallback(
    (signal) =>
      !identity && user?.role === 'admin'
        ? api.get(root + '/hybrid-report', { signal })
        : Promise.resolve(null),
    [identity, user?.role],
  );
  const hybrid = useApi(loadHybrid, [identity, user?.role]);
  useEffect(() => {
    if (!jobs.data?.items.some((job) => ['queued', 'running'].includes(job.status)))
      return undefined;
    const timer = setTimeout(jobs.retry, 3000);
    return () => clearTimeout(timer);
  }, [jobs.data, jobs.retry]);
  async function perform(operation) {
    setBusy(true);
    setError(null);
    try {
      await operation();
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  async function submit(event, action) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    for (const key of Object.keys(values)) if (values[key] === '') delete values[key];
    for (const key of [
      'evidence_ids',
      'contradictory_evidence',
      'relationship_types',
      'hidden_nodes',
    ])
      if (values[key])
        values[key] = values[key]
          .split(',')
          .map((v) => v.trim())
          .filter(Boolean);
    if (values.amount_paise !== undefined) values.amount_paise = Number(values.amount_paise);
    if (values.source_id) {
      values.source = { kind: values.source_kind, id: values.source_id };
      delete values.source_kind;
      delete values.source_id;
    }
    await perform(async () => {
      await api.post(`${root}/${identity}/commands`, {
        ...values,
        action,
        expected_revision: state.data.revision,
      });
      setMessage('Saved a new immutable case revision.');
      state.retry();
      part.retry();
    });
  }
  async function create(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    values.sources = referral ? [{ kind: referral.kind, id: referral.id }] : [];
    await perform(async () => {
      const result = await api.post(root, values);
      navigate(`/investigations/${result.id}`);
    });
  }
  async function grant(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const previous = access.data.members.find((m) => m.id === values.user_id);
    await perform(async () => {
      await api.post(root + '/access', {
        user_id: values.user_id,
        roles: values.roles
          .split(',')
          .map((r) => r.trim())
          .filter(Boolean),
        departments: values.departments
          .split(',')
          .map((r) => r.trim())
          .filter(Boolean),
        expected_revision: previous?.revision || 0,
      });
      access.retry();
      setMessage('Investigation grant revision saved.');
    });
  }
  async function download(format) {
    await perform(async () => {
      const text = await api.get(`${root}/${identity}/reports/${format}?report_type=${reportType}`);
      const blob = new Blob([text], { type: format === 'csv' ? 'text/csv' : 'text/html' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `synthetic-${identity}.${format}`;
      link.click();
      URL.revokeObjectURL(url);
    });
  }
  async function savePolicy(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    await perform(async () => {
      const transitions = structuredClone(access.data.permitted_transitions);
      for (const edge of values.disabled
        .split(',')
        .map((v) => v.trim())
        .filter(Boolean)) {
        const [from, to] = edge.split('>');
        if (!transitions[from]?.includes(to))
          throw new Error('Use a supported FROM>TO transition from the policy below.');
        transitions[from] = transitions[from].filter((target) => target !== to);
      }
      await api.post(root + '/policy', {
        expected_revision: access.data.policy_revision,
        transitions,
        reason: values.reason,
      });
      access.retry();
      setMessage('Saved an append-only lifecycle policy revision.');
    });
  }
  const row = state.data;
  let items = part.data?.items || [];
  if (['contractors', 'projects', 'agencies'].includes(tab))
    items = items.filter((e) =>
      (tab === 'projects' ? ['projects', 'contracts'] : [tab]).includes(e.kind),
    );
  if (tab === 'transactions')
    items = items.filter((e) =>
      ['transactions', 'payments', 'allocations', 'invoices'].includes(e.source?.kind),
    );
  if (tab === 'documents')
    items = items.filter((e) =>
      ['documents', 'credentials', 'financials', 'measurements', 'inspections'].includes(
        e.source?.kind,
      ),
    );
  return (
    <>
      <PageHeader
        eyebrow="Synthetic financial investigation"
        title={identity ? row?.title || 'Investigation workspace' : 'Investigation Command Center'}
        description="Evidence-led review, independent of experimental model promotion. Estimated exposure is not established loss."
      />
      {message && <p role="status">{message}</p>}
      {error && (
        <p role="alert">
          {typeof error.message === 'string'
            ? error.message
            : 'The command could not be recorded. Check source references and current revision.'}
        </p>
      )}
      <AsyncState
        loading={state.loading || access.loading}
        error={state.error || access.error}
        onRetry={() => {
          state.retry();
          access.retry();
        }}
      >
        {!identity && row && access.data && (
          <>
            <div className="metric-grid">
              {[
                'open_cases',
                'closed_cases',
                'unassigned_cases',
                'awaiting_review',
                'awaiting_responses',
                'overdue_tasks',
                'estimated_exposure_paise',
                'verified_discrepancy_paise',
                'recovered_paise',
                'outstanding_recovery_paise',
              ].map((key) => (
                <article className="metric-card" key={key}>
                  <span>{label(key)}</span>
                  <strong>
                    {key.endsWith('_paise')
                      ? row.summary[key] == null
                        ? 'Unavailable'
                        : formatMoney(row.summary[key])
                      : row.summary[key]}
                  </strong>
                </article>
              ))}
            </div>
            <section className="panel">
              <h2>Case registry</h2>
              <form
                className="intelligence-filters"
                onSubmit={(event) => {
                  event.preventDefault();
                  setParams(
                    new URLSearchParams(
                      [...new FormData(event.currentTarget)].filter(([, v]) => v),
                    ),
                  );
                }}
              >
                {[
                  'q',
                  'status',
                  'category',
                  'priority',
                  'investigator_id',
                  'department_id',
                  'state_id',
                  'district_id',
                  'contractor',
                  'agency',
                  'project',
                  'review_status',
                  'financial_year',
                  'min_exposure_paise',
                  'max_exposure_paise',
                  'recovery_status',
                ].map((key) => (
                  <label key={key}>
                    {key === 'q' ? 'Search case title or ID' : label(key)}
                    <input name={key} defaultValue={params.get(key) || ''} />
                  </label>
                ))}
                <label>
                  Historical date
                  <input name="as_of" type="date" defaultValue={params.get('as_of') || ''} />
                </label>
                <button className="button">Apply case filters</button>
              </form>
              <DataTable
                label="Investigation case registry"
                rows={row.items}
                rowKey={(r) => r.id}
                columns={[
                  {
                    key: 'title',
                    label: 'Case',
                    render: (r) => <Link to={`/investigations/${r.id}`}>{r.title}</Link>,
                  },
                  ...['category', 'status', 'priority', 'review_status'].map((key) => ({
                    key,
                    label: label(key),
                    render: (r) => label(r[key]),
                  })),
                ]}
              />
              {!row.items.length && (
                <p>
                  No accessible cases match this scope. Create a manual referral or inspect a stored
                  financial observation below.
                </p>
              )}
              {row.next_cursor && (
                <button
                  className="button"
                  onClick={() =>
                    setParams({ ...Object.fromEntries(params), after: row.next_cursor })
                  }
                >
                  Next cases
                </button>
              )}
              <details>
                <summary>Workload and analytical definitions</summary>
                <Value name="summary" value={row.summary} />
              </details>
            </section>
            {access.data?.capabilities.includes('create') && (
              <section className="panel">
                <h2>Create investigation referral</h2>
                {referral && (
                  <p>
                    Selected source: {referral.kind} / {referral.id}. Source evidence will be
                    snapshotted.
                  </p>
                )}
                <form className="investigation-form" onSubmit={create}>
                  <label>
                    Case title
                    <input name="title" minLength="5" maxLength="180" required />
                  </label>
                  <label>
                    Category
                    <select name="category">
                      {categories.map((c) => (
                        <option key={c} value={c}>
                          {label(c)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Initiation source
                    <select
                      name="initiation_source"
                      key={referral?.id || 'manual'}
                      defaultValue={referral?.initiation_source || 'manual_audit'}
                    >
                      {[
                        'manual_audit',
                        'agency_referral',
                        'financial_rule',
                        'reconciliation',
                        'compliance',
                        'project',
                        'procurement',
                        'reviewed_alert',
                        'experimental_research',
                      ].map((c) => (
                        <option key={c} value={c}>
                          {label(c)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Reporting authority
                    <input name="reporting_authority" required minLength="3" />
                  </label>
                  <label>
                    Department ID
                    <input
                      name="department_id"
                      key={referral?.id || 'department'}
                      defaultValue={referral?.department_id || ''}
                      required
                    />
                  </label>
                  <label>
                    Priority
                    <select name="priority">
                      {['normal', 'low', 'high', 'urgent'].map((p) => (
                        <option key={p}>{p}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Description and preliminary reason
                    <textarea name="description" minLength="10" maxLength="4000" required />
                  </label>
                  <button className="button" disabled={busy}>
                    Create evidence-led case
                  </button>
                </form>
              </section>
            )}
            {observations.data && (
              <section className="panel">
                <h2>Financial and contextual observations</h2>
                <label>
                  Observation channel
                  <select
                    value={observationChannel}
                    onChange={(e) => setObservationChannel(e.target.value)}
                  >
                    <option value="financial_rule">Accounting checks</option>
                    <option value="temporal">Experimental temporal observations</option>
                    <option value="contextual_statistical">
                      Experimental contextual observations
                    </option>
                  </select>
                </label>
                <p>
                  Accounting rules and unpromoted statistical signals are separate channels. A
                  referral starts review, not a violation.
                </p>
                <DataTable
                  label="Financial observation referrals"
                  rows={observations.data.items}
                  rowKey={(r) => r.id}
                  columns={[
                    { key: 'detector_id', label: 'Check', render: (r) => label(r.detector_id) },
                    { key: 'channel', label: 'Channel' },
                    {
                      key: 'entity_id',
                      label: 'Payment',
                      render: (r) => (
                        <SourceLink source={{ kind: 'transactions', id: r.entity_id }} />
                      ),
                    },
                    {
                      key: 'action',
                      label: 'Review',
                      render: (r) => (
                        <button
                          className="button"
                          onClick={() => {
                            setReferral({
                              initiation_source:
                                r.channel === 'financial_rule'
                                  ? 'financial_rule'
                                  : 'experimental_research',
                              kind: 'rule_observations',
                              id: r.id,
                              department_id: r.department_id,
                            });
                            window.scrollTo({ top: 0, behavior: 'instant' });
                          }}
                        >
                          Prepare referral
                        </button>
                      ),
                    },
                  ]}
                />
                {!observations.data.items.length && (
                  <p>
                    No published observations yet. Authorized administrators can run the national
                    pass; manual referrals remain available.
                  </p>
                )}
              </section>
            )}
            {user?.role === 'admin' && (
              <>
                <section className="panel">
                  <h2>Investigation specialty grants</h2>
                  <p>
                    Global admin privileges do not authorize case findings. Grant specialties
                    explicitly; empty department scope means all departments in the selected
                    dataset.
                  </p>
                  <p>Roles: {access.data?.specialties.join(', ')}</p>
                  <form className="investigation-form" onSubmit={grant}>
                    <label>
                      Application user ID
                      <select name="user_id" defaultValue={access.data.actor_id} required>
                        {(access.data.users || []).map((member) => (
                          <option key={member.id} value={member.id}>
                            {member.email}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Specialties, comma-separated
                      <input name="roles" placeholder="director,senior_investigator" />
                    </label>
                    <label>
                      Department IDs, comma-separated
                      <input name="departments" />
                    </label>
                    <button className="button" disabled={busy}>
                      Save specialty grant
                    </button>
                  </form>
                  <Value name="members" value={access.data?.members || []} />
                  {access.data.permitted_transitions && (
                    <details>
                      <summary>Dataset lifecycle policy</summary>
                      <p>
                        Disable safe transitions using FROM&gt;TO, separated by commas. Blank
                        restores the supported graph. Mandatory supervision checks remain enforced.
                      </p>
                      <form className="investigation-form" onSubmit={savePolicy}>
                        <label>
                          Disabled transitions
                          <input
                            name="disabled"
                            defaultValue={Object.entries(access.data.permitted_transitions)
                              .flatMap(([from, targets]) =>
                                targets
                                  .filter((to) => !access.data.transitions[from]?.includes(to))
                                  .map((to) => `${from}>${to}`),
                              )
                              .join(',')}
                          />
                        </label>
                        <label>
                          Policy reason
                          <textarea name="reason" minLength="10" required />
                        </label>
                        <button className="button" disabled={busy}>
                          Save lifecycle policy revision
                        </button>
                      </form>
                      <Value name="policy" value={access.data.transitions} />
                    </details>
                  )}
                </section>
                <section className="panel">
                  <h2>National observation processing</h2>
                  {hybrid.data?.report && (
                    <>
                      <h3>Frozen hybrid confirmation</h3>
                      <p>
                        Validation-selected channel: {hybrid.data.report.selection.primary}. Model
                        activation remains restricted. These are controlled synthetic results.
                      </p>
                      <DataTable
                        label="Hybrid confirmation metrics"
                        rows={Object.entries(hybrid.data.report.channels).map(([name, result]) => ({
                          name,
                          ...result.metrics,
                        }))}
                        rowKey={(r) => r.name}
                        columns={[
                          { key: 'name', label: 'Detection channel' },
                          ...[
                            'precision',
                            'recall',
                            'f1',
                            'average_precision',
                            'false_positive_rate',
                            'scenario_recall',
                          ].map((key) => ({
                            key,
                            label: label(key),
                            render: (r) => r[key]?.toFixed(3) ?? 'Unavailable',
                          })),
                        ]}
                      />
                    </>
                  )}
                  <button
                    className="button"
                    disabled={
                      busy ||
                      jobs.data?.items.some((j) =>
                        ['queued', 'running', 'completed'].includes(j.status),
                      )
                    }
                    onClick={() =>
                      perform(async () => {
                        await api.post(root + '/national-jobs', {});
                        jobs.retry();
                      })
                    }
                  >
                    Run or resume national pass
                  </button>
                  <Value name="jobs" value={jobs.data?.items || []} />
                  <p>
                    Full eligible rule/context inference is separate from national ML training. No
                    test labels are used.
                  </p>
                </section>
              </>
            )}
          </>
        )}
        {identity && row && (
          <>
            <div className="heading-actions">
              <label>
                Report category
                <select
                  aria-label="Report category"
                  value={reportType}
                  onChange={(e) => setReportType(e.target.value)}
                >
                  {[
                    'preliminary',
                    'financial',
                    'contractor',
                    'project',
                    'agency',
                    'procurement',
                    'multi_entity',
                    'evidence',
                    'findings',
                    'closure',
                    'recovery',
                  ].map((type) => (
                    <option value={type} key={type}>
                      {label(type)}
                    </option>
                  ))}
                </select>
              </label>
              <Link className="button subtle" to="/investigations">
                Case registry
              </Link>
              <span>
                {row.id} · revision {row.revision} · {label(row.status)}
              </span>
              <button className="button" onClick={() => download('html')} disabled={busy}>
                Report / save PDF
              </button>
              <button className="button subtle" onClick={() => download('csv')} disabled={busy}>
                Export report CSV
              </button>
            </div>
            <nav className="profile-tabs" aria-label="Investigation workspace sections">
              {tabs.map(([title, key]) => (
                <button
                  key={key}
                  className={`button ${key === tab ? 'primary' : 'subtle'}`}
                  aria-pressed={key === tab}
                  onClick={() =>
                    setParams({
                      ...(params.get('as_of') ? { as_of: params.get('as_of') } : {}),
                      tab: key,
                    })
                  }
                >
                  {title}
                </button>
              ))}
            </nav>
            {tab === 'overview' && (
              <section className="panel">
                <h2>Case scope and financial exposure</h2>
                <p>{row.description}</p>
                <p>
                  {row.reporting_authority} · department {row.department_id} ·{' '}
                  {label(row.review_status)}
                </p>
                <div className="metric-grid">
                  {Object.entries(row.financials)
                    .filter(([key]) => key.endsWith('_paise'))
                    .map(([key, value]) => (
                      <article className="metric-card" key={key}>
                        <span>{label(key.replace('_paise', ''))}</span>
                        <strong>{value == null ? 'Unavailable' : formatMoney(value)}</strong>
                      </article>
                    ))}
                </div>
                <p className="muted">{row.financials.notice}</p>
                <p>{row.watermark}</p>
              </section>
            )}
            {tab === 'graph' ? (
              <CaseGraph identity={identity} entities={part.data?.items || []} />
            ) : tab !== 'overview' ? (
              <section className="panel">
                <h2>{tabs.find(([, key]) => key === tab)?.[0] || 'Workspace records'}</h2>
                <AsyncState loading={part.loading} error={part.error} onRetry={part.retry}>
                  {!items.length && (
                    <p>
                      No records have been added to this section. Use an authorized action below, or
                      ask the assigned investigator to collect supporting evidence.
                    </p>
                  )}
                  {items.map((item, i) => (
                    <article className="investigation-record" key={item.id || item.revision || i}>
                      <h3>
                        {item.title || item.source?.id || item.id || `Revision ${item.revision}`}
                      </h3>
                      {item.source && <SourceLink source={item.source} />}
                      {item.kind && <SourceLink source={item} />}
                      {item.content_checksum && (
                        <p>
                          Integrity checksum: <code>{item.content_checksum}</code>
                        </p>
                      )}
                      <p>
                        {item.status ||
                          item.relation ||
                          item.event?.action ||
                          item.verification ||
                          'Stored record'}
                      </p>
                      <details>
                        <summary>Record details and history</summary>
                        <Value
                          name="record"
                          value={Object.fromEntries(
                            Object.entries(item).filter(
                              ([key]) => !['snapshot', 'content_checksum'].includes(key),
                            ),
                          )}
                        />
                      </details>
                      {item.snapshot && (
                        <details>
                          <summary>Inspect collected source evidence</summary>
                          <Value name="snapshot" value={item.snapshot} />
                        </details>
                      )}
                    </article>
                  ))}
                  {part.data?.next_offset != null && (
                    <button
                      className="button"
                      onClick={() =>
                        setParams({
                          ...Object.fromEntries(params),
                          tab,
                          offset: part.data.next_offset,
                        })
                      }
                    >
                      Next records
                    </button>
                  )}
                </AsyncState>
              </section>
            ) : null}
            {tab === 'documents' && (
              <section className="panel">
                <h2>Immutable access and export custody</h2>
                <button className="button subtle" onClick={() => setCustodyOpen((value) => !value)}>
                  {custodyOpen ? 'Hide custody journal' : 'Load custody journal'}
                </button>
                {custodyOpen && (
                  <AsyncState
                    loading={custody.loading}
                    error={custody.error}
                    onRetry={custody.retry}
                  >
                    <DataTable
                      label="Evidence custody journal"
                      rows={custody.data?.items || []}
                      rowKey={(item) => item.id}
                      columns={[
                        'evidence_id',
                        'action',
                        'actor_id',
                        'at',
                        'sequence',
                        'checksum',
                        'previous_checksum',
                      ].map((key) => ({ key, label: label(key) }))}
                    />
                    <p>
                      Registration and verification events also remain in each evidence record and
                      case revision. Access/export events are append-only. This is a synthetic
                      demonstration, not legally certified custody.
                    </p>
                  </AsyncState>
                )}
              </section>
            )}
            {params.get('as_of') && (
              <p>
                Historical snapshot: {params.get('as_of')}.{' '}
                <Link to={`/investigations/${identity}`}>
                  Open the current revision to make changes
                </Link>
                .
              </p>
            )}
            {tab !== 'timeline' && !params.get('as_of') && (
              <CaseForm
                key={tab}
                row={row}
                tab={tab}
                access={access.data}
                onSubmit={submit}
                busy={busy}
              />
            )}
          </>
        )}
      </AsyncState>
    </>
  );
}
