import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import BundleImport from '../src/components/BundleImport';
import ScoredPayments from '../src/components/ScoredPayments';
import { api, apiRequest } from '../src/services/api';

vi.mock('../src/services/api', () => ({ apiRequest: vi.fn(), api: { get: vi.fn() } }));
beforeEach(() => vi.clearAllMocks());
afterEach(cleanup);

it('requires the correct seven-file selection and assigns all files to the request', async () => {
  const refresh = vi.fn();
  apiRequest.mockResolvedValue({
    transactions: 50000,
    vendors: 10000,
    agencies: 10000,
    review_recommended: 1200,
    notice: 'Synthetic only',
    scope: 'Held-out evaluation only',
  });
  render(
    <MemoryRouter>
      <BundleImport onComplete={refresh} />
    </MemoryRouter>,
  );
  const input = screen.getByLabelText('Training pack files');
  fireEvent.change(input, { target: { files: [new File(['x'], 'wrong.csv')] } });
  expect(screen.getByRole('button', { name: 'Import, train and score' })).toBeDisabled();
  const names = [
    'transactions.csv',
    'vendors.csv',
    'agencies.csv',
    'transaction_labels.csv',
    'vendor_labels.csv',
    'agency_labels.csv',
    'temporal_splits.csv',
  ];
  fireEvent.change(input, { target: { files: names.map((name) => new File(['x'], name)) } });
  fireEvent.click(screen.getByLabelText('Confirm replacement of the current active dataset'));
  fireEvent.click(screen.getByRole('button', { name: 'Import, train and score' }));
  expect(await screen.findByText('Import complete:')).toBeInTheDocument();
  expect(apiRequest.mock.calls[0][0]).toContain('confirm_replace=true');
  expect(apiRequest.mock.calls[0][1].body.getAll('files').map((file) => file.name)).toEqual(names);
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(screen.getByRole('link', { name: 'View agency profiles' })).toHaveAttribute(
    'href',
    '/profiles/agencies',
  );
});

it('accepts a ZIP, shows a server validation error, and allows retry', async () => {
  apiRequest.mockRejectedValue(new Error('Vendor IDs do not match'));
  render(
    <MemoryRouter>
      <BundleImport onComplete={vi.fn()} />
    </MemoryRouter>,
  );
  fireEvent.change(screen.getByLabelText('Training pack files'), {
    target: { files: [new File(['x'], 'pack.zip')] },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Import, train and score' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Vendor IDs do not match');
  expect(screen.getByRole('button', { name: 'Import, train and score' })).toBeEnabled();
});

it('browses scored payments with links, filter and pagination', async () => {
  api.get.mockResolvedValue({
    total: 30,
    items: [
      {
        transaction_id: 'TX-1',
        vendor: 'Example Vendor',
        agency: 'Agency',
        amount_paise: 10000,
        supervised_prediction: { score: 0.9, split: 'test' },
      },
    ],
  });
  render(
    <MemoryRouter>
      <ScoredPayments />
    </MemoryRouter>,
  );
  expect(await screen.findByText('90.0 / 100')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'TX-1' })).toHaveAttribute('href', '/investigation/TX-1');
  fireEvent.click(screen.getByRole('button', { name: 'Next scores' }));
  expect(await screen.findByText('90.0 / 100')).toBeInTheDocument();
  expect(api.get.mock.calls.at(-1)[0]).toContain('offset=25');
  fireEvent.click(screen.getByLabelText('Show payments recommended for review only'));
  expect(await screen.findByText('90.0 / 100')).toBeInTheDocument();
  expect(api.get.mock.calls.at(-1)[0]).toContain('review_only=false');
});
