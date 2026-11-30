import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it, vi } from 'vitest';
import FinancialIntelligence from '../src/pages/FinancialIntelligence';
import { server } from './testServer';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
const options = {
  geography: [
    { id: 'STATE1', name: 'Synthetic state', entity_type: 'state' },
    { id: 'DIST1', name: 'Synthetic district', entity_type: 'district', state_id: 'STATE1' },
    {
      id: 'CITY1',
      name: 'Synthetic city',
      entity_type: 'city',
      state_id: 'STATE1',
      district_id: 'DIST1',
    },
  ],
  departments: [{ id: 'D1', name: 'Synthetic department' }],
  sectors: ['health'],
};
function mount(path = '/intelligence/expenditure') {
  server.use(http.get('/api/v1/intelligence/options', () => HttpResponse.json(options)));
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/intelligence/:module" element={<FinancialIntelligence />} />
      </Routes>
    </MemoryRouter>,
  );
}
const base = {
  designation: 'SYNTHETIC DEMONSTRATION',
  dataset_id: 'one',
  calculation_version: 'finance-v1',
};

it('retains shared scope between modules and cascades geography', async () => {
  const requests = [];
  server.use(
    http.get('/api/v1/intelligence/:module', ({ request, params }) => {
      requests.push(new URL(request.url).search);
      return HttpResponse.json({
        ...base,
        metrics: { net_disbursements_paise: 13000, unavailable_metric: null },
        items: [{ id: 'T1', amount_paise: 13000 }],
        ranking:
          params.module === 'expenditure'
            ? [{ _id: 'STATE1', amount_paise: 13000, records: 1 }]
            : undefined,
        basis: 'Settled external cash; internal releases excluded',
      });
    }),
  );
  mount();
  expect(
    await screen.findByText('Settled external cash; internal releases excluded'),
  ).toBeInTheDocument();
  expect(screen.getByText('Unavailable: insufficient source evidence')).toBeInTheDocument();
  fireEvent.click(screen.getByText(/Shared analytical filters/));
  fireEvent.change(screen.getByLabelText('State / union territory'), {
    target: { value: 'STATE1' },
  });
  fireEvent.change(screen.getByLabelText('District'), { target: { value: 'DIST1' } });
  fireEvent.change(screen.getByLabelText('City / rural location'), { target: { value: 'CITY1' } });
  fireEvent.change(screen.getByLabelText('Financial year starts (April)'), {
    target: { value: '2024' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Apply shared filters' }));
  await waitFor(() =>
    expect(requests.some((query) => query.includes('financial_year=2024'))).toBe(true),
  );
  expect(screen.getByRole('link', { name: 'Budget intelligence' }).getAttribute('href')).toContain(
    'state_id=STATE1',
  );
  fireEvent.click(screen.getByRole('link', { name: 'Budget intelligence' }));
  expect(await screen.findByRole('heading', { name: 'Budget intelligence' })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('State / union territory'), { target: { value: '' } });
  expect(screen.getByLabelText('District')).toHaveValue('');
  expect(screen.getByLabelText('City / rural location')).toHaveValue('');
  fireEvent.click(screen.getByRole('button', { name: 'Reset all filters' }));
  expect(screen.getByLabelText('Financial year starts (April)')).toHaveValue(null);
});

it('opens supporting records, pages evidence and downloads a scoped CSV', async () => {
  const queries = [];
  server.use(
    http.get('/api/v1/intelligence/payments', ({ request }) => {
      queries.push(new URL(request.url).search);
      return HttpResponse.json({
        ...base,
        metrics: { invoice_count: 2 },
        items: [{ id: 'INV1', outstanding_paise: 6000, ageing_bucket: 'due_date_unavailable' }],
        next_cursor: queries.length === 1 ? 'INV1' : null,
        missing_metrics: ['contractual_due_date'],
      });
    }),
    http.get('/api/v1/intelligence/payments/export', () =>
      HttpResponse.text('SYNTHETIC DEMONSTRATION,6000'),
    ),
  );
  vi.stubGlobal(
    'URL',
    Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:test'), revokeObjectURL: vi.fn() }),
  );
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  mount('/intelligence/payments?agency_id=A1');
  expect(await screen.findByRole('link', { name: 'INV1' })).toHaveAttribute(
    'href',
    '/government/invoices/INV1',
  );
  fireEvent.click(screen.getByRole('button', { name: 'Next evidence page' }));
  await waitFor(() => expect(queries.at(-1)).toContain('after=INV1'));
  fireEvent.click(screen.getByRole('button', { name: 'Export scoped CSV' }));
  await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
});

it('shows stored flow edges and evidence instead of invented accounts', async () => {
  server.use(
    http.get('/api/v1/intelligence/fund-flow', () =>
      HttpResponse.json({
        ...base,
        edges: [
          {
            id: 'T1',
            source: 'A1',
            destination: 'C1',
            amount_paise: 12000,
            category: 'final_expenditure',
            evidence_kind: 'transactions',
            evidence_id: 'T1',
          },
        ],
        metrics: { internal_transfer_excluded: true },
        notice: 'Unknown source accounts remain unknown',
      }),
    ),
  );
  mount('/intelligence/fund-flow');
  expect(await screen.findByText('Unknown source accounts remain unknown')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Open stored evidence' })).toHaveAttribute(
    'href',
    '/government/transactions/T1',
  );
});

it('exposes validation errors without silently discarding filters', async () => {
  server.use(
    http.get('/api/v1/intelligence/expenditure', () =>
      HttpResponse.json({ detail: 'Month needs a year' }, { status: 422 }),
    ),
  );
  mount('/intelligence/expenditure?month=1');
  expect(await screen.findByText('Month needs a year')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
});

it.each([
  ['month', '2024-04', 'calendar_year=2024', 'month=4'],
  ['financial_year', '2024-25', 'financial_year=2024', 'group_by=financial_year'],
])('drills into %s using valid filter values', async (group, value, expected, retained) => {
  const queries = [];
  server.use(
    http.get('/api/v1/intelligence/expenditure', ({ request }) => {
      queries.push(new URL(request.url).search);
      return HttpResponse.json({
        ...base,
        ranking: [
          { _id: value, amount_paise: 13000, records: 1 },
          { _id: null, amount_paise: 0, records: 0 },
        ],
      });
    }),
  );
  mount(`/intelligence/expenditure?group_by=${group}&agency_id=A1`);
  fireEvent.click(await screen.findByRole('button', { name: value }));
  await waitFor(() => expect(queries.at(-1)).toContain(expected));
  expect(queries.at(-1)).toContain(retained);
  expect(queries.at(-1)).toContain('agency_id=A1');
  expect(screen.getByRole('button', { name: 'Unspecified source' })).toBeDisabled();
});
