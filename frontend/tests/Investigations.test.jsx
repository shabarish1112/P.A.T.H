import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { delay, http, HttpResponse } from 'msw';
import { afterEach, expect, it, vi } from 'vitest';
import Investigations from '../src/pages/Investigations';
import { server } from './testServer';

const auth = vi.hoisted(() => ({ role: 'admin' }));
vi.mock('../src/contexts/AuthContext', () => ({ useAuth: () => ({ user: auth }) }));
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  auth.role = 'admin';
});
const root = '/api/v1/investigations';
const capabilities = [
  'create',
  'assign',
  'work',
  'evidence',
  'financial',
  'response',
  'review',
  'recovery',
];
const member = {
  id: 'U',
  email: 'officer@example.com',
  roles: ['director', 'senior_investigator'],
  departments: ['D'],
};
const caseRow = {
  id: 'C1',
  category: 'financial_discrepancy',
  priority: 'normal',
  title: 'Review financial evidence',
  description: 'A synthetic referral for supporting evidence.',
  department_id: 'D',
  reporting_authority: 'Audit office',
  status: 'preliminary_review',
  review_status: 'draft',
  revision: 1,
  capabilities,
  transitions: ['case_opened'],
  financials: { estimated_exposure_paise: null, recovered_paise: 0 },
  watermark: 'SYNTHETIC DEMONSTRATION',
};
function mount(path = '/investigations/C1', options = {}) {
  let revision = 1;
  const commands = [];
  server.use(
    http.get(root + '/access', async () => {
      if (options.slowAccess) await delay(150);
      return HttpResponse.json({
        actor_id: 'U',
        users: [member],
        grant: {},
        members: [member],
        capabilities: options.readonly ? [] : capabilities,
        specialties: ['director'],
        transitions: {},
        ...(options.policy
          ? {
              policy_revision: 0,
              permitted_transitions: { observation_received: ['preliminary_review'] },
              transitions: { observation_received: ['preliminary_review'] },
            }
          : {}),
      });
    }),
    http.get(root, () =>
      HttpResponse.json({
        summary: {
          open_cases: 1,
          closed_cases: 0,
          workload: { U: 1 },
          estimated_exposure_paise: null,
        },
        items: options.empty ? [] : [caseRow],
        next_cursor: null,
      }),
    ),
    http.get(root + '/national-jobs', () => HttpResponse.json({ items: [] })),
    http.get(root + '/hybrid-report', () =>
      HttpResponse.json({
        report: {
          selection: { primary: 'rules' },
          channels: { rules: { metrics: { precision: 1, recall: 0.58, f1: 0.74 } } },
        },
      }),
    ),
    http.get(root + '/observations', () =>
      HttpResponse.json({
        items: [
          {
            id: 'O1',
            department_id: 'D',
            detector_id: 'allocation',
            channel: 'financial_rule',
            entity_id: 'T1',
          },
        ],
      }),
    ),
    http.get(root + '/C1', () =>
      options.error
        ? HttpResponse.json({ detail: 'Outside authorized scope' }, { status: 403 })
        : HttpResponse.json({
            ...caseRow,
            revision,
            capabilities: options.readonly ? [] : capabilities,
          }),
    ),
    http.get(root + '/C1/parts/custody', () =>
      HttpResponse.json({
        items: [
          {
            id: 'J1',
            evidence_id: 'EV1',
            action: 'accessed',
            actor_id: 'U',
            sequence: 1,
            checksum: 'stored-checksum',
            previous_checksum: null,
            at: '2026-11-29T12:00:00Z',
          },
        ],
        next_offset: null,
      }),
    ),
    http.get(root + '/C1/parts/:part', ({ params }) =>
      HttpResponse.json({
        items:
          params.part === 'entities'
            ? [{ kind: 'contractors', id: 'CON', relation: 'context' }]
            : params.part === 'evidence'
              ? [
                  {
                    id: 'EV1',
                    source: { kind: 'transactions', id: 'T1' },
                    content_checksum: 'abc',
                    snapshot: { amount_paise: 1000 },
                    events: [],
                    classification: 'internal',
                  },
                ]
              : options.record
                ? [
                    {
                      id: 'R1',
                      title: 'Existing record',
                      status: 'pending',
                      amount_paise: 100,
                      description: null,
                      active: true,
                    },
                  ]
                : [],
        next_offset: null,
      }),
    ),
    http.get(root + '/C1/graph', () =>
      HttpResponse.json({ nodes: [], edges: [], notice: 'Stored context only.' }),
    ),
    http.post(root + '/C1/commands', async ({ request }) => {
      const body = await request.json();
      commands.push(body);
      revision += 1;
      return options.commandError
        ? HttpResponse.json({ detail: 'Revision conflict' }, { status: 409 })
        : HttpResponse.json({ id: 'C1', revision });
    }),
    http.post(root + '/access', async ({ request }) => {
      commands.push(await request.json());
      return HttpResponse.json({ revision: 2 });
    }),
    http.post(root + '/policy', async ({ request }) => {
      commands.push(await request.json());
      return HttpResponse.json({ revision: 1 });
    }),
    http.post(root, async ({ request }) => {
      commands.push(await request.json());
      return HttpResponse.json({ id: 'C1', revision: 1 });
    }),
    http.post(root + '/national-jobs', () => HttpResponse.json({ status: 'queued' })),
    http.get(root + '/C1/reports/:format', ({ params }) =>
      HttpResponse.text(
        params.format === 'html' ? '<html>SYNTHETIC DEMONSTRATION</html>' : 'Synthetic,report',
      ),
    ),
  );
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/investigations" element={<Investigations />} />
        <Route path="/investigations/:identity" element={<Investigations />} />
      </Routes>
    </MemoryRouter>,
  );
  return commands;
}

it('shows case metrics, filters, scoped registry and frozen confirmation results', async () => {
  mount('/investigations');
  expect(await screen.findByRole('heading', { name: 'Case registry' })).toBeInTheDocument();
  expect(
    await screen.findByRole('table', { name: 'Hybrid confirmation metrics' }),
  ).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Search case title or ID'), {
    target: { value: 'financial' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Apply case filters' }));
  expect(await screen.findByRole('link', { name: 'Review financial evidence' })).toHaveAttribute(
    'href',
    '/investigations/C1',
  );
  fireEvent.change(await screen.findByLabelText('Observation channel'), {
    target: { value: 'temporal' },
  });
  expect(await screen.findByRole('button', { name: 'Prepare referral' })).toBeInTheDocument();
});

it('waits for authorization data when case statistics arrive first', async () => {
  mount('/investigations?source_kind=exceptions&source_id=E1', { slowAccess: true });
  expect(
    await screen.findByRole('heading', { name: 'Create investigation referral' }),
  ).toBeInTheDocument();
  expect(screen.queryByText('P.A.T.H. could not render this view.')).not.toBeInTheDocument();
});

it('creates an evidence referral and navigates to the persisted case', async () => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  const commands = mount('/investigations');
  fireEvent.click(await screen.findByRole('button', { name: 'Prepare referral' }));
  fireEvent.change(screen.getByLabelText('Case title'), {
    target: { value: 'Review invoice allocation' },
  });
  fireEvent.change(screen.getByLabelText('Reporting authority'), {
    target: { value: 'Audit office' },
  });
  fireEvent.change(screen.getByLabelText('Description and preliminary reason'), {
    target: { value: 'Review source allocation evidence.' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Create evidence-led case' }));
  expect(
    await screen.findByRole('heading', { name: 'Case scope and financial exposure' }),
  ).toBeInTheDocument();
  expect(commands[0].sources).toEqual([{ kind: 'rule_observations', id: 'O1' }]);
  expect(commands[0].department_id).toBe('D');
});

it('records specialty grants with an explicit revision', async () => {
  const commands = mount('/investigations', { empty: true });
  await screen.findByRole('heading', { name: 'Investigation specialty grants' });
  fireEvent.change(screen.getByLabelText('Specialties, comma-separated'), {
    target: { value: 'director, senior_investigator' },
  });
  fireEvent.change(screen.getByLabelText('Department IDs, comma-separated'), {
    target: { value: 'D' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Save specialty grant' }));
  expect(await screen.findByText('Investigation grant revision saved.')).toBeInTheDocument();
  expect(commands[0]).toMatchObject({
    roles: ['director', 'senior_investigator'],
    departments: ['D'],
  });
});

it('submits transitions with the current revision and displays errors', async () => {
  const commands = mount('/investigations/C1', { commandError: true });
  await screen.findByLabelText('Action');
  fireEvent.change(screen.getByLabelText('Reason or observation'), {
    target: { value: 'Open evidence review now.' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Save immutable revision' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Revision conflict');
  expect(commands[0]).toMatchObject({
    action: 'transition',
    expected_revision: 1,
    status: 'case_opened',
  });
});

it('lazy-loads all workspace tabs and renders source evidence and typed entities', async () => {
  mount('/investigations/C1', { record: true });
  await screen.findByRole('heading', { name: 'Case scope and financial exposure' });
  for (const title of [
    'Related entities',
    'Financial evidence',
    'Transaction analysis',
    'Contractor intelligence',
    'Projects and contracts',
    'Agency relationships',
    'Documents and custody',
    'Investigation notes',
    'Assigned tasks',
    'Simulated responses',
    'Findings',
    'Supervisory review',
    'Financial recovery',
    'Historical timeline',
  ]) {
    fireEvent.click(screen.getByRole('button', { name: title, exact: true }));
    await screen.findByRole('heading', { name: title, exact: true });
  }
  fireEvent.click(screen.getByRole('button', { name: 'Financial evidence', exact: true }));
  expect(await screen.findByRole('link', { name: 'transactions: T1' })).toHaveAttribute(
    'href',
    '/intelligence/document-chain/T1',
  );
  fireEvent.click(screen.getByText('Inspect collected source evidence'));
  expect(screen.getByText('₹10')).toBeInTheDocument();
});

it.each([
  ['Assigned tasks', 'task', { 'Task title': 'Check invoice', 'Due date': '2026-12-01' }],
  ['Assigned tasks', 'task_status', { 'Existing record ID': 'R1' }],
  ['Simulated responses', 'response_request', { 'Due date': '2026-12-01' }],
  ['Simulated responses', 'response', { 'Existing record ID': 'R1' }],
  ['Simulated responses', 'response_review', { 'Existing record ID': 'R1' }],
  [
    'Findings',
    'finding',
    {
      'Applicable policy or financial rule': 'Recorded policy',
      'Evidence limitations': 'Synthetic only',
      'Supporting evidence IDs, comma-separated': 'EV1, EV2',
      'Contradictory evidence IDs, comma-separated': 'EV3',
      'Amount in integer paise (₹1 = 100 paise)': '100',
      'Canonical financial source key, kind:ID (required for financial impact)': 'transactions:T1',
    },
  ],
  ['Supervisory review', 'finding_review', { 'Existing record ID': 'R1' }],
  [
    'Financial recovery',
    'recovery',
    { 'Approved finding ID': 'R1', 'Amount in integer paise (₹1 = 100 paise)': '100' },
  ],
  ['Financial recovery', 'settlement', { 'Existing record ID': 'R1', 'Source record ID': 'REC1' }],
  [
    'Financial recovery',
    'recovery_adjustment',
    {
      'Existing record ID': 'R1',
      'Updated approved finding ID': 'F2',
      'Amount in integer paise (₹1 = 100 paise)': '100',
    },
  ],
  ['Documents and custody', 'evidence_event', { 'Existing record ID': 'EV1' }],
  ['Investigation notes', 'note', {}],
])('serializes %s action %s as a strict case command', async (tab, action, fields) => {
  const commands = mount('/investigations/C1');
  await screen.findByLabelText('Action');
  fireEvent.click(screen.getByRole('button', { name: tab, exact: true }));
  fireEvent.change(screen.getByLabelText('Action'), { target: { value: action } });
  for (const [name, value] of Object.entries(fields))
    fireEvent.change(screen.getByLabelText(name), { target: { value } });
  fireEvent.change(screen.getByLabelText('Reason or observation'), {
    target: { value: 'Stored supporting investigation evidence.' },
  });
  fireEvent.submit(screen.getByRole('button', { name: 'Save immutable revision' }).closest('form'));
  await waitFor(() => expect(commands.length).toBe(1));
  expect(commands[0].action).toBe(action);
  if (action === 'finding')
    expect(commands[0]).toMatchObject({
      amount_paise: 100,
      evidence_ids: ['EV1', 'EV2'],
      contradictory_evidence: ['EV3'],
    });
  if (action === 'settlement')
    expect(commands[0].source).toEqual({ kind: 'transactions', id: 'REC1' });
});

it('loads a bounded relationship graph only on request', async () => {
  mount('/investigations/C1');
  await screen.findByLabelText('Action');
  fireEvent.click(screen.getByRole('button', { name: 'Relationship graph', exact: true }));
  fireEvent.click(await screen.findByRole('button', { name: 'Expand stored relationships' }));
  expect(await screen.findByText('Stored context only.')).toBeInTheDocument();
  expect(screen.getByText('No stored relationships exist at this cutoff.')).toBeInTheDocument();
});

it('respects read-only and unauthorized states', async () => {
  auth.role = 'analyst';
  mount('/investigations/C1', { readonly: true });
  expect(
    await screen.findByText('Your current specialty has read access to this section.'),
  ).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Save immutable revision' })).not.toBeInTheDocument();
});

it('exports an authenticated watermarked report', async () => {
  vi.stubGlobal(
    'URL',
    class extends URL {
      static createObjectURL() {
        return 'blob:report';
      }
      static revokeObjectURL() {}
    },
  );
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  mount('/investigations/C1');
  fireEvent.click(await screen.findByRole('button', { name: 'Report / save PDF' }));
  await waitFor(() => expect(HTMLAnchorElement.prototype.click).toHaveBeenCalled());
  vi.unstubAllGlobals();
});

it('versions lifecycle policy while preserving supported edges', async () => {
  const commands = mount('/investigations', { policy: true });
  fireEvent.click(await screen.findByText('Dataset lifecycle policy'));
  fireEvent.change(screen.getByLabelText('Disabled transitions'), {
    target: { value: 'observation_received>preliminary_review' },
  });
  fireEvent.change(screen.getByLabelText('Policy reason'), {
    target: { value: 'Pause new case intake while reviewing the procedure.' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Save lifecycle policy revision' }));
  expect(
    await screen.findByText('Saved an append-only lifecycle policy revision.'),
  ).toBeInTheDocument();
  expect(commands[0]).toMatchObject({
    expected_revision: 0,
    transitions: { observation_received: [] },
  });
});

it('lazy-loads the access/export custody journal', async () => {
  mount('/investigations/C1');
  await screen.findByLabelText('Action');
  fireEvent.click(screen.getByRole('button', { name: 'Documents and custody', exact: true }));
  fireEvent.click(screen.getByRole('button', { name: 'Load custody journal' }));
  expect(
    await screen.findByRole('table', { name: 'Evidence custody journal' }),
  ).toBeInTheDocument();
});

it('preserves the historical date across tabs and prevents historical edits', async () => {
  mount('/investigations/C1?as_of=2026-11-01');
  expect(
    await screen.findByRole('link', { name: 'Open the current revision to make changes' }),
  ).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Financial evidence', exact: true }));
  expect(
    await screen.findByRole('heading', { name: 'Financial evidence', exact: true }),
  ).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Save immutable revision' })).not.toBeInTheDocument();
});
