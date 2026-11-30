import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it, vi } from 'vitest';
import Forensics from '../src/pages/Forensics';
import { server } from './testServer';

const auth = vi.hoisted(() => ({ user: { role: 'admin' } }));
vi.mock('../src/contexts/AuthContext', () => ({ useAuth: () => auth }));
afterEach(() => {
  cleanup();
  auth.user = { role: 'admin' };
});
const model = {
  id: 'M1',
  algorithm: 'if',
  entity_type: 'transactions',
  split_counts: { train: 30, validation: 30, test: 30 },
  training_seconds: 0.2,
};
function mount(path = '/forensics/lab') {
  server.use(
    http.get('/api/v1/research/status', () => HttpResponse.json({ benchmarks: [], jobs: [] })),
    http.get('/api/v1/forensics/models', () => HttpResponse.json({ items: [model] })),
    http.get('/api/v1/forensics/jobs', () => HttpResponse.json({ items: [] })),
    http.get('/api/v1/forensics/evaluations', () => HttpResponse.json({ items: [] })),
  );
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/forensics/:mode" element={<Forensics />} />
        <Route path="/forensics/:mode/:identity" element={<Forensics />} />
      </Routes>
    </MemoryRouter>,
  );
}

it('submits real chronological configuration and exposes registry actions', async () => {
  let submitted;
  server.use(
    http.post('/api/v1/forensics/jobs', async ({ request }) => {
      submitted = await request.json();
      return HttpResponse.json({ id: 'J1', status: 'queued' }, { status: 202 });
    }),
  );
  mount();
  expect(await screen.findByRole('table', { name: 'Forensic model registry' })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Maximum sampled snapshots'), { target: { value: '90' } });
  fireEvent.click(screen.getByRole('button', { name: 'Generate, train, evaluate and register' }));
  await waitFor(() => expect(submitted?.max_rows).toBe(90));
  expect(submitted.algorithms).toEqual(['if', 'eif', 'dif', 'statistical']);
  expect(submitted.train_through < submitted.validation_through).toBe(true);
  expect(screen.getByRole('button', { name: 'Activate / rollback' })).toBeInTheDocument();
});

it('keeps protected evaluation and training controls away from analysts', async () => {
  auth.user = { role: 'analyst' };
  mount();
  expect(await screen.findByRole('table', { name: 'Forensic model registry' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Evaluate labels' })).not.toBeInTheDocument();
  expect(screen.queryByText('Historical training configuration')).not.toBeInTheDocument();
});

it('shows evidence and preserves revision information in a human decision', async () => {
  let decision;
  server.use(
    http.get('/api/v1/forensics/alerts', () =>
      HttpResponse.json({
        total: 1,
        items: [
          {
            id: 'A1',
            entity_id: 'T1',
            entity_type: 'transactions',
            algorithm: 'if',
            score: 0.98,
            review_status: 'pending',
          },
        ],
      }),
    ),
    http.get('/api/v1/forensics/alerts/A1', () =>
      HttpResponse.json({
        entity_id: 'T1',
        algorithm: 'if',
        score: 0.98,
        threshold: 0.95,
        observations: [
          { feature: 'invoice_ratio', observed: 4, training_median: 1, robust_deviation: 3 },
        ],
        source_lineage: [{ kind: 'invoices', id: 'INV1' }],
        context: { contractor_id: 'C1' },
        missing_features: [],
        reviews: [],
        revision: 0,
        related_detections: [],
      }),
    ),
    http.post('/api/v1/forensics/alerts/A1/review', async ({ request }) => {
      decision = await request.json();
      return HttpResponse.json({ status: 'under_review' });
    }),
  );
  mount('/forensics/alerts');
  fireEvent.click(await screen.findByRole('link', { name: 'T1' }));
  expect(await screen.findByRole('link', { name: 'invoices: INV1' })).toHaveAttribute(
    'href',
    '/government/invoices/INV1',
  );
  fireEvent.change(screen.getByLabelText('Outcome'), { target: { value: 'under_review' } });
  fireEvent.change(screen.getByLabelText('Evidence and reason'), {
    target: { value: 'Inspect the supporting invoice approval' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Record validation revision' }));
  await waitFor(() => expect(decision?.expected_revision).toBe(0));
  expect(decision.status).toBe('under_review');
});

it('shows bounded stored graph evidence and its historical cutoff', async () => {
  server.use(
    http.get('/api/v1/forensics/graph/C1', () =>
      HttpResponse.json({
        nodes: [{ id: 'C1' }, { id: 'A1' }],
        components: [['C1', 'A1']],
        notice: 'Stored historical facts only',
        edges: [
          {
            source: 'contractors:C1',
            target: 'agencies:A1',
            relationship: 'awarded_contract',
            effective_from: '2020-01-01',
            evidence: { kind: 'contracts', id: 'CON1' },
          },
        ],
      }),
    ),
  );
  mount('/forensics/graph?contractor_id=C1&as_of=2021-01-01');
  expect(await screen.findByRole('link', { name: 'CON1' })).toHaveAttribute(
    'href',
    '/government/contracts/CON1',
  );
  expect(screen.getByLabelText('Historical cutoff')).toHaveValue('2021-01-01');
  expect(screen.getByText('Stored historical facts only')).toBeInTheDocument();
});
