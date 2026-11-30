import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import AutomaticAnalysis from '../src/components/AutomaticAnalysis';
import { api } from '../src/services/api';

vi.mock('../src/services/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));
afterEach(cleanup);
beforeEach(() => vi.clearAllMocks());

it('polls the automatic pipeline and refreshes results once all models complete', async () => {
  api.get
    .mockResolvedValueOnce({
      job_id: 'job',
      status: 'running',
      progress: 46,
      message: 'Running EIF',
      model_runs: { if: 'a' },
    })
    .mockResolvedValue({
      job_id: 'job',
      status: 'completed',
      progress: 100,
      message: 'All complete',
      model_runs: { if: 'a', eif: 'b', dif: 'c' },
    });
  const completed = vi.fn();
  render(
    <MemoryRouter>
      <AutomaticAnalysis onComplete={completed} />
    </MemoryRouter>,
  );
  expect(await screen.findByText(/Running EIF/)).toBeInTheDocument();
  expect(
    await screen.findByRole('link', { name: 'View dashboard results' }, { timeout: 4000 }),
  ).toHaveAttribute('href', '/');
  expect(screen.getByText('IF complete · EIF complete · DIF complete')).toBeInTheDocument();
  expect(completed).toHaveBeenCalledTimes(1);
});

it('retries all models with one action after a failure', async () => {
  api.get
    .mockResolvedValueOnce({
      job_id: 'old',
      status: 'failed',
      progress: 100,
      message: 'Retry',
      model_runs: {},
    })
    .mockResolvedValue({
      job_id: 'new',
      status: 'completed',
      progress: 100,
      message: 'Finished',
      model_runs: { if: 'a', eif: 'b', dif: 'c' },
    });
  api.post.mockResolvedValue({ job_id: 'new', status: 'queued', progress: 0 });
  render(
    <MemoryRouter>
      <AutomaticAnalysis />
    </MemoryRouter>,
  );
  fireEvent.click(await screen.findByRole('button', { name: 'Retry automatic analysis' }));
  expect(await screen.findByText(/Finished/)).toBeInTheDocument();
  expect(api.post).toHaveBeenCalledWith('/api/models/automatic', null);
});

it('explains the empty state and recovers a status request failure', async () => {
  api.get.mockRejectedValueOnce(new Error('offline')).mockResolvedValue(null);
  render(
    <MemoryRouter>
      <AutomaticAnalysis />
    </MemoryRouter>,
  );
  fireEvent.click(await screen.findByRole('button', { name: 'Refresh analysis status' }));
  expect(await screen.findByText(/No model selection is needed/)).toBeInTheDocument();
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
});
