import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import Datasets from '../src/pages/Datasets';
let datasetItems = [];
afterEach(() => {
  cleanup();
  datasetItems = [];
});

vi.mock('../src/contexts/AuthContext', () => ({ useAuth: () => ({ user: { role: 'admin' } }) }));
vi.mock('../src/contexts/ToastContext', () => ({ useToast: () => ({ push: vi.fn() }) }));
vi.mock('../src/hooks/data', () => ({
  useDatasets: () => ({
    data: { items: datasetItems },
    loading: false,
    error: null,
    retry: vi.fn(),
  }),
}));
vi.mock('../src/services/api', () => ({
  api: { get: vi.fn().mockResolvedValue({ items: [], total: 0 }) },
  apiRequest: vi.fn().mockResolvedValue({
    rows_accepted: 1,
    rows_received: 2,
    issues: [{ row: 3, reason: 'bad date' }],
  }),
}));

describe('Datasets', () => {
  it('keeps one analysis and score panel when a new dataset becomes active', async () => {
    datasetItems = [{ dataset_id: 'first', is_active: true }];
    const view = render(<Datasets />);
    datasetItems = [{ dataset_id: 'second', is_active: true }];
    view.rerender(<Datasets />);
    await waitFor(() =>
      expect(screen.getAllByRole('heading', { name: 'Automatic ML analysis' })).toHaveLength(1),
    );
    expect(screen.getAllByRole('heading', { name: 'Supervised payment results' })).toHaveLength(1);
  });
  it('renders validation issues returned by upload', async () => {
    const user = userEvent.setup();
    render(<Datasets />);
    const file = new File(['x'], 'data.csv', { type: 'text/csv' });
    await user.upload(screen.getByLabelText('CSV file'), file);
    fireEvent.submit(screen.getByRole('button', { name: 'Upload and validate' }).closest('form'));
    expect(await screen.findByText('Row 3')).toBeInTheDocument();
    expect(screen.getByText('bad date')).toBeInTheDocument();
  });
});
