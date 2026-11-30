import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it, vi } from 'vitest';
import Governance from '../src/pages/Governance';
import { server } from './testServer';

vi.mock('../src/contexts/AuthContext', () => ({ useAuth: () => ({ user: { role: 'admin' } }) }));
afterEach(cleanup);

it('records a real case transition and displays immutable history', async () => {
  const row = { id: 'C1', title: 'Check registration', status: 'open', revision: 1 };
  server.use(
    http.get('/api/v1/governance/cases/C1', () => HttpResponse.json(row)),
    http.get('/api/v1/governance/cases/C1/history', () => HttpResponse.json({ items: [row] })),
    http.post('/api/v1/governance/cases/C1/transitions', async ({ request }) => {
      const body = await request.json();
      expect(body.expected_revision).toBe(1);
      expect(body.to_status).toBe('assigned');
      row.status = 'assigned';
      row.revision = 2;
      return HttpResponse.json(row);
    }),
  );
  render(
    <MemoryRouter initialEntries={['/compliance/C1']}>
      <Routes>
        <Route path="/compliance/:identity" element={<Governance kind="cases" />} />
      </Routes>
    </MemoryRouter>,
  );
  expect(await screen.findByRole('heading', { name: 'Check registration' })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Reason'), { target: { value: 'Assign verification' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save new revision' }));
  expect(await screen.findByRole('heading', { name: /assigned · Revision 2/ })).toBeInTheDocument();
});

it('shows document watermark and revisions using authorized API data', async () => {
  const row = { id: 'D1', title: 'Synthetic agreement', status: 'archived', revision: 1 };
  server.use(
    http.get('/api/v1/governance/documents/D1', () => HttpResponse.json(row)),
    http.get('/api/v1/governance/documents/D1/history', () => HttpResponse.json({ items: [row] })),
    http.get('/api/v1/governance/documents/D1/preview', () =>
      HttpResponse.json({
        content: 'SYNTHETIC DEMONSTRATION — NOT AN OFFICIAL GOVERNMENT DOCUMENT.',
      }),
    ),
  );
  render(
    <MemoryRouter initialEntries={['/documents/D1']}>
      <Routes>
        <Route path="/documents/:identity" element={<Governance kind="documents" />} />
      </Routes>
    </MemoryRouter>,
  );
  expect(await screen.findByText(/NOT AN OFFICIAL GOVERNMENT DOCUMENT/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Download synthetic document' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Save new revision' })).not.toBeInTheDocument();
});

it('creates a scoped case and displays latest-state compliance counts', async () => {
  let created = false;
  server.use(
    http.get('/api/v1/governance/cases', () =>
      HttpResponse.json({
        items: created
          ? [
              {
                id: 'C2',
                title: 'New observation',
                status: 'open',
                revision: 1,
              },
            ]
          : [],
      }),
    ),
    http.get('/api/v1/governance/cases/dashboard/summary', () =>
      HttpResponse.json({
        compliance_statuses: { compliant: 12, expired: 2 },
        case_statuses: { open: 3 },
        definition: 'Latest known state per requirement',
        scope_notice: 'Entire selected dataset',
      }),
    ),
    http.post('/api/v1/governance/cases', async ({ request }) => {
      const body = await request.json();
      expect(body.contractor_id).toBe('C1');
      expect(body.exposure_paise).toBe(100);
      created = true;
      return HttpResponse.json({ id: 'C2' }, { status: 201 });
    }),
  );
  render(
    <MemoryRouter>
      <Governance kind="cases" />
    </MemoryRouter>,
  );
  expect(await screen.findByText('Latest known state per requirement')).toBeInTheDocument();
  expect(screen.getByText('3 open cases')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'New observation' } });
  fireEvent.change(screen.getAllByLabelText('Contractor ID').at(-1), { target: { value: 'C1' } });
  fireEvent.change(screen.getByLabelText('Observation'), {
    target: { value: 'Check supporting evidence' },
  });
  fireEvent.change(screen.getByLabelText('Financial exposure (paise)'), {
    target: { value: '100' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Save new revision' }));
  expect(await screen.findByRole('link', { name: 'New observation' })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Effective on'), { target: { value: '2020-01-01' } });
  fireEvent.click(screen.getByRole('button', { name: 'Apply scope' }));
  fireEvent.click(screen.getByRole('button', { name: 'Reset scope' }));
});
