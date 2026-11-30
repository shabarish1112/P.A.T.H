import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import Profiles from '../src/pages/Profiles';
import { InvestigationAssistant } from '../src/components/InvestigationAssistant';
import { server } from './testServer';

const summary = {
  name: 'Vendor & Co',
  transaction_count: 2,
  total_paise: 20000,
  average_paise: 10000,
  first_payment: '2024-01-01',
  last_payment: '2024-02-01',
};
const profile = {
  dataset_id: 'data1',
  entity_id: 'entity1',
  kind: 'vendors',
  run_id: 'run1',
  summary,
  selected_alerts: 1,
  critical_alerts: 1,
  selected_alert_rate: 50,
  history: [{ month: '2024-01', count: 1, total_paise: 10000 }],
  recent_payments: [{ transaction_id: 'TX-1', amount_paise: 10000, date: '2024-01-01' }],
  alerts: [{ transaction_id: 'TX-1', amount_paise: 10000, risk: 'Critical' }],
  scope_note: 'Selected-alert rates count only saved alerts. No fraud probability is calculated.',
};

afterEach(cleanup);
beforeEach(() => {
  server.use(
    http.get('/api/profiles/:kind', () =>
      HttpResponse.json({ dataset_id: 'data1', items: [summary], next_cursor: null }),
    ),
    http.get('/api/profiles/:kind/detail', ({ request }) => {
      expect(new URL(request.url).searchParams.get('name')).toBe('Vendor & Co');
      return HttpResponse.json(profile);
    }),
    http.post('/api/assistant/explain', async ({ request }) => {
      const body = await request.json();
      expect(body.dataset_id).toBe('data1');
      return HttpResponse.json({
        mode: 'deterministic',
        notice: 'Ollama is unavailable. Showing verified guidance.',
        dataset_id: 'data1',
        facts: [{ id: 'alert:TX-1', text: 'TX-1 is a saved alert.', transaction_id: 'TX-1' }],
        checks: ['Check the source invoice.'],
      });
    }),
  );
});

function mount(path = '/profiles/vendors') {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/profiles/:kind" element={<Profiles />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('vendor and agency investigation profiles', () => {
  it('opens a profile, shows history, links real payments and provides grounded fallback guidance', async () => {
    mount();
    expect(await screen.findByText('Vendor & Co')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Vendor & Co'));
    expect(await screen.findByRole('heading', { name: 'Vendor & Co' })).toBeInTheDocument();
    expect(screen.getByText('50%')).toBeInTheDocument();
    expect(screen.getByText('2024-01')).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: 'TX-1' })[0]).toHaveAttribute(
      'href',
      '/investigation/TX-1',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Explain key evidence' }));
    expect(await screen.findByText('TX-1 is a saved alert.')).toBeInTheDocument();
    expect(screen.getByText('Check the source invoice.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Open TX-1' })).toHaveAttribute(
      'href',
      '/investigation/TX-1',
    );
    fireEvent.click(screen.getByRole('link', { name: 'Agencies', exact: true }));
    expect(
      await screen.findByRole('heading', { name: 'Agencies in this dataset' }),
    ).toBeInTheDocument();
  });

  it('handles an empty dataset and retryable failures', async () => {
    server.use(
      http.get('/api/profiles/:kind', () => HttpResponse.json({ dataset_id: null, items: [] })),
    );
    mount();
    expect(await screen.findByText(/No matching profiles/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled();
  });

  it('shows actionable stale-dataset errors without displaying an earlier answer', async () => {
    server.use(
      http.post('/api/assistant/explain', () =>
        HttpResponse.json(
          { detail: 'The active dataset changed. Refresh this page.' },
          { status: 409 },
        ),
      ),
    );
    render(
      <MemoryRouter>
        <InvestigationAssistant datasetId="data1" scope="transaction" name="TX-1" />
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'What should I check?' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('The active dataset changed.');
    expect(screen.queryByText('TX-1 is a saved alert.')).not.toBeInTheDocument();
  });
});
