import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import App from '../src/App';
import { AuthProvider } from '../src/contexts/AuthContext';
import { ToastProvider } from '../src/contexts/ToastContext';
import { clearAccessToken } from '../src/services/api';
import { server } from './testServer';
import detail from './fixtures/investigation.json';

let signedIn;
let queries;
let details;
const user = { id: 'U', email: 'officer@example.com', role: 'admin', is_active: true };
const row = {
  id: 'A',
  run_id: 'published',
  transaction_id: 'TX-1',
  vendor: 'Vendor A',
  agency: 'Agency A',
  amount_paise: 1002,
  score: 0.8,
  risk: 'High',
  rank: 1,
  review_status: 'Unreviewed',
};

beforeEach(() => {
  signedIn = true;
  queries = [];
  details = [];
  clearAccessToken();
  server.use(
    http.post('/api/auth/refresh', () =>
      signedIn
        ? HttpResponse.json({ access_token: 'restored' })
        : new HttpResponse(null, { status: 401 }),
    ),
    http.post('/api/auth/login', () => {
      signedIn = true;
      return HttpResponse.json({ access_token: 'logged-in' });
    }),
    http.get('/api/auth/me', () => HttpResponse.json({ user })),
    http.post('/api/auth/logout', () => {
      signedIn = false;
      return HttpResponse.json({ message: 'Logged out' });
    }),
    http.get('/api/analytics/insights', () =>
      HttpResponse.json({ status: 'no_dataset', narrative: 'No dataset selected.' }),
    ),
    http.get('/api/v1/ecosystem/selection/options', () => HttpResponse.json({ items: [] })),
    http.get('/api/anomalies/export', ({ request }) => {
      queries.push(new URL(request.url).searchParams);
      return HttpResponse.text('transaction_id,amount_paise\nTX-1,1002');
    }),
    http.get('/api/anomalies', ({ request }) => {
      queries.push(new URL(request.url).searchParams);
      return HttpResponse.json({
        items: [row],
        total: 120,
        active_run_id: 'published',
        selected_run_id: 'published',
        dataset_id: 'D',
        selected_model_label: 'IF',
        review_capacity: 500,
        available_runs: [{ run_id: 'published', model: 'if', label: 'IF' }],
      });
    }),
    http.get('/api/transactions/:id', ({ request }) => {
      details.push(new URL(request.url).searchParams);
      return HttpResponse.json({ ...detail, transaction_id: 'TX-1', run_id: 'published' });
    }),
    http.get('/api/*', () => HttpResponse.json({ items: [], points: [] })),
  );
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
function Location() {
  const location = useLocation();
  return (
    <output data-testid="location">{location.pathname + location.search + location.hash}</output>
  );
}
function mount(entry = '/anomalies') {
  render(
    <MemoryRouter initialEntries={[entry]}>
      <AuthProvider>
        <ToastProvider>
          <App />
          <Location />
        </ToastProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}
async function signIn() {
  fireEvent.change(await screen.findByLabelText('Email'), { target: { value: user.email } });
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'P'.repeat(16) } });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in', exact: true }));
}

it('returns to the complete protected location after sign-in', async () => {
  signedIn = false;
  mount('/anomalies?risk=High&q=Agency#results');
  await signIn();
  await screen.findByRole('heading', { name: 'Anomaly Explorer' });
  expect(screen.getByTestId('location')).toHaveTextContent('/anomalies?risk=High&q=Agency#results');
});

it('rejects an external original-route value and provides truthful password recovery', async () => {
  signedIn = false;
  mount({ pathname: '/login', state: { from: '//external.example/' } });
  const input = await screen.findByLabelText('Password');
  fireEvent.click(screen.getByRole('button', { name: 'Show password' }));
  expect(input).toHaveAttribute('type', 'text');
  fireEvent.click(screen.getByRole('button', { name: 'Hide password' }));
  expect(input).toHaveAttribute('type', 'password');
  fireEvent.click(screen.getByRole('button', { name: 'Forgot password?' }));
  expect(document.getElementById('password-recovery')).toHaveTextContent(
    'does not send self-service recovery emails',
  );
  await signIn();
  await waitFor(() => expect(screen.getByTestId('location').textContent).toBe('/'));
});

it('does not pretend logout succeeded when the server cannot confirm it', async () => {
  server.use(http.post('/api/auth/logout', () => HttpResponse.error()));
  mount();
  fireEvent.click(await screen.findByRole('button', { name: 'Logout', exact: true }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Sign-out could not be confirmed');
  expect(signedIn).toBe(true);
  expect(screen.getByRole('button', { name: 'Logout', exact: true })).toBeEnabled();
});

it('combines filters, preserves paging and carries model context through investigation and back', async () => {
  mount();
  await screen.findByRole('link', { name: 'TX-1' });
  fireEvent.change(screen.getByLabelText('Search'), { target: { value: 'Agency A' } });
  fireEvent.change(screen.getByLabelText('Risk'), { target: { value: 'High' } });
  fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'amount' } });
  fireEvent.change(screen.getByLabelText('Order'), { target: { value: 'desc' } });
  fireEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  await waitFor(() => expect(queries.at(-1).get('q')).toBe('Agency A'));
  expect(queries.at(-1).get('risk')).toBe('High');
  expect(queries.at(-1).get('sort')).toBe('amount');
  fireEvent.click(screen.getByRole('button', { name: 'Next', exact: true }));
  await waitFor(() => expect(queries.at(-1).get('offset')).toBe('50'));
  const link = await screen.findByRole('link', { name: 'TX-1' });
  expect(link).toHaveAttribute('href', '/investigation/TX-1?run_id=published');
  fireEvent.click(link);
  await waitFor(() => expect(details.at(-1).get('run_id')).toBe('published'));
  fireEvent.click(await screen.findByRole('link', { name: 'Back to review queue' }));
  await screen.findByRole('heading', { name: 'Anomaly Explorer' });
  expect(screen.getByTestId('location')).toHaveTextContent('page=2');
  expect(screen.getByLabelText('Search')).toHaveValue('Agency A');
  fireEvent.click(screen.getByRole('button', { name: 'Reset filters' }));
  await waitFor(() => expect(screen.getByTestId('location').textContent).toBe('/anomalies'));
});

it('exports the full matching selection without the current page offset', async () => {
  Object.defineProperty(URL, 'createObjectURL', {
    configurable: true,
    value: vi.fn(() => 'blob:report'),
  });
  Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() });
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  mount('/anomalies?risk=High&agency=Health&page=2');
  const button = await screen.findByRole('button', { name: 'Export matching CSV' });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
  expect(queries.at(-1).get('risk')).toBe('High');
  expect(queries.at(-1).get('agency')).toBe('Health');
  expect(queries.at(-1).get('offset')).toBeNull();
  expect(queries.at(-1).get('limit')).toBe('5000');
});

it('restores a persistent model job from its URL and cancels it through the real control', async () => {
  let cancelled = false;
  const jobId = 'a'.repeat(32);
  server.use(
    http.get('/api/models/automatic', () => HttpResponse.json(null)),
    http.get(`/api/models/jobs/${jobId}`, () =>
      HttpResponse.json({
        job_id: jobId,
        status: 'queued',
        progress: 0,
        message: 'Awaiting persistent worker',
      }),
    ),
    http.post(`/api/models/jobs/${jobId}/cancel`, () => {
      cancelled = true;
      return HttpResponse.json({
        job_id: jobId,
        status: 'failed',
        progress: 0,
        message: 'Cancelled before execution',
      });
    }),
  );
  mount(`/control?job=${jobId}`);
  await screen.findByText('Awaiting persistent worker');
  fireEvent.click(screen.getByText('Advanced manual model controls'));
  fireEvent.click(screen.getByRole('button', { name: 'Cancel analysis' }));
  await waitFor(() => expect(cancelled).toBe(true));
  expect((await screen.findAllByText('Cancelled before execution')).length).toBeGreaterThan(0);
  expect(screen.queryByRole('button', { name: 'Cancel analysis' })).not.toBeInTheDocument();
});
