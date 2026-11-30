import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it, vi } from 'vitest';
import { FinancialActions } from '../src/components/FinancialActions';
import { FinancialLedger } from '../src/components/FinancialLedger';
import FinancialDocuments from '../src/pages/FinancialDocuments';
import FinancialIntelligence from '../src/pages/FinancialIntelligence';
import { server } from './testServer';

const auth = vi.hoisted(() => ({ user: { role: 'reviewer' } }));
vi.mock('../src/contexts/AuthContext', () => ({ useAuth: () => auth }));
afterEach(() => {
  cleanup();
  auth.user = { role: 'reviewer' };
});

it('opens the actual supporting workflow for each risk indicator with its scope', async () => {
  server.use(
    http.get('/api/v1/intelligence/options', () => HttpResponse.json({})),
    http.get('/api/v1/intelligence/risk', () =>
      HttpResponse.json({
        available_dimensions: ['agency_concentration'],
        indicators: [
          {
            indicator: 'award_concentration',
            dimension: 'agency_concentration',
            explanation: 'One contractor exceeds the configured threshold.',
          },
        ],
      }),
    ),
  );
  render(
    <MemoryRouter initialEntries={['/intelligence/risk?agency_id=A1']}>
      <Routes>
        <Route path="/intelligence/:module" element={<FinancialIntelligence />} />
      </Routes>
    </MemoryRouter>,
  );
  expect(await screen.findByRole('link', { name: 'Inspect supporting evidence' })).toHaveAttribute(
    'href',
    '/intelligence/procurement?agency_id=A1',
  );
});

it('records an assessment with the selected scope and surfaces failures', async () => {
  let requested;
  server.use(
    http.post('/api/v1/intelligence/risk/assess', ({ request }) => {
      requested = new URL(request.url).search;
      return HttpResponse.json({ id: 'R1', status: 'insufficient_information' });
    }),
  );
  render(<FinancialActions module="risk" query="agency_id=A1" row={{}} onRefresh={vi.fn()} />);
  fireEvent.click(screen.getByRole('button', { name: 'Save evidence-backed assessment' }));
  expect(await screen.findByRole('status')).toHaveTextContent('R1');
  expect(requested).toContain('agency_id=A1');
  server.use(
    http.post('/api/v1/intelligence/risk/assess', () =>
      HttpResponse.json({ detail: 'Assessment unavailable' }, { status: 409 }),
    ),
  );
  fireEvent.click(screen.getByRole('button', { name: 'Save evidence-backed assessment' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Assessment unavailable');
});

it('hides write actions for analysts', () => {
  auth.user = { role: 'analyst' };
  render(<FinancialActions module="risk" query="" row={{}} onRefresh={vi.fn()} />);
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('keeps scoped ledger context when opening a transaction', async () => {
  server.use(
    http.get('/api/v1/intelligence/expenditure', () =>
      HttpResponse.json({
        dataset_id: 'one',
        metrics: { eligible_transactions: 1, net_disbursements_paise: 13000 },
        items: [{ id: 'T1', _net_paise: 13000 }],
      }),
    ),
  );
  render(
    <MemoryRouter initialEntries={['/transactions?agency_id=A1']}>
      <FinancialLedger />
    </MemoryRouter>,
  );
  expect(await screen.findByRole('link', { name: 'T1' })).toHaveAttribute(
    'href',
    '/investigation/T1?agency_id=A1',
  );
});

it('refreshes the evidence chain after preparing synthetic summaries', async () => {
  let prepared = false;
  server.use(
    http.get('/api/v1/intelligence/document-chain/T1', () =>
      HttpResponse.json({
        nodes: [{ kind: 'transactions', record: { id: 'T1' } }],
        missing: [],
        documents: prepared
          ? [{ id: 'D1', title: 'Synthetic source summary', revision: 1, status: 'draft' }]
          : [],
      }),
    ),
    http.post('/api/v1/intelligence/document-chain/T1/prepare', () => {
      prepared = true;
      return HttpResponse.json({ created: 1 });
    }),
  );
  render(
    <MemoryRouter initialEntries={['/chain/T1']}>
      <Routes>
        <Route path="/chain/:transactionId" element={<FinancialDocuments />} />
      </Routes>
    </MemoryRouter>,
  );
  fireEvent.click(
    await screen.findByRole('button', { name: 'Prepare synthetic source summaries' }),
  );
  await waitFor(() =>
    expect(screen.getByRole('link', { name: /Synthetic source summary/ })).toHaveAttribute(
      'href',
      '/documents/D1',
    ),
  );
});
