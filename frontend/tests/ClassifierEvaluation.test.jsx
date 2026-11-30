import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';

import ClassifierEvaluation from '../src/components/ClassifierEvaluation';
import { api } from '../src/services/api';

vi.mock('../src/services/api', () => ({ api: { get: vi.fn() } }));

beforeEach(() => vi.clearAllMocks());

it('shows held-out synthetic performance separately from active data', async () => {
  api.get.mockResolvedValue({
    available: true,
    notice: 'Synthetic only',
    limitations: ['Uncalibrated'],
    test: { records: 100, precision: 0.9, recall: 0.7, confusion_matrix: { fn: 3 } },
  });
  render(<ClassifierEvaluation />);
  expect(await screen.findByText('90.0%')).toBeInTheDocument();
  expect(screen.getByText('70.0%')).toBeInTheDocument();
  expect(screen.getByText(/independent of the currently uploaded dataset/)).toBeInTheDocument();
});

it('explains missing training and supports retry after a failure', async () => {
  api.get
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValue({ available: false, notice: 'Synthetic only' });
  render(<ClassifierEvaluation />);
  fireEvent.click(await screen.findByRole('button', { name: 'Retry evaluation' }));
  expect(await screen.findByText(/No classifier has been trained/)).toBeInTheDocument();
});
