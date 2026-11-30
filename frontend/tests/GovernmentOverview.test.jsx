import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it, vi } from 'vitest';
import GovernmentOverview from '../src/components/GovernmentOverview';
import { server } from './testServer';
vi.mock('../src/contexts/AuthContext', () => ({ useAuth: () => ({ user: { role: 'admin' } }) }));
afterEach(cleanup);
it('shows database-derived regional totals and reports a failed dataset activation', async () => {
  server.use(
    http.get('/api/v1/ecosystem/selection/options', () =>
      HttpResponse.json({
        active_dataset_id: 'D1',
        items: [
          { dataset_id: 'D1', filename: 'National' },
          { dataset_id: 'D2', filename: 'Baseline' },
        ],
      }),
    ),
    http.get('/api/v1/ecosystem/dashboard/summary', () =>
      HttpResponse.json({
        dataset_id: 'D1',
        cutoff: '2026-11-26',
        metrics: { disbursements_paise: 10000, transactions: 2 },
        regions: [{ _id: 'S1', name: 'Synthetic region', amount_paise: 10000, transactions: 2 }],
      }),
    ),
    http.post('/api/v1/ecosystem/selection/D2', () =>
      HttpResponse.json({ detail: 'Dataset unavailable' }, { status: 409 }),
    ),
  );
  render(
    <MemoryRouter>
      <GovernmentOverview />
    </MemoryRouter>,
  );
  expect(await screen.findByRole('link', { name: 'Synthetic region' })).toHaveAttribute(
    'href',
    '/government/projects?state_id=S1',
  );
  fireEvent.change(screen.getByLabelText('Expenditure region'), { target: { value: 'S1' } });
  fireEvent.change(screen.getByLabelText('Active dataset'), { target: { value: 'D2' } });
  expect(await screen.findByRole('alert')).toBeInTheDocument();
});
