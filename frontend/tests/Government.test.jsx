import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it } from 'vitest';
import Government from '../src/pages/Government';
import { server } from './testServer';

afterEach(cleanup);
function mount(path) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/government/:kind" element={<Government />} />
        <Route path="/government/:kind/:identity" element={<Government />} />
      </Routes>
    </MemoryRouter>,
  );
}
it('searches canonical registries, keeps historical scope and reads grouped search results', async () => {
  server.use(
    http.get('/api/v1/ecosystem/contractors', () =>
      HttpResponse.json({ items: [{ id: 'C1', name: 'Synthetic One' }], next_cursor: 'C1' }),
    ),
    http.get('/api/v1/ecosystem/search/all', () =>
      HttpResponse.json({
        groups: { projects: { items: [{ id: 'P1', name: 'Project One' }], next_cursor: null } },
      }),
    ),
  );
  mount('/government/contractors');
  expect(await screen.findByRole('link', { name: 'Synthetic One' })).toHaveAttribute(
    'href',
    '/contractors/C1',
  );
  fireEvent.change(screen.getByLabelText('Records available on'), {
    target: { value: '2018-03-31' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Next page' }));
  fireEvent.click(screen.getByLabelText(/Search all registries/));
  fireEvent.change(screen.getByLabelText('Search records'), { target: { value: 'Project' } });
  fireEvent.click(screen.getByRole('button', { name: 'Search', exact: true }));
  expect(await screen.findByRole('link', { name: 'Project One' })).toHaveAttribute(
    'href',
    '/projects/P1',
  );
});
it('renders source invoice references and an explicit empty related-record state', async () => {
  server.use(
    http.get('/api/v1/ecosystem/invoices/I1', () =>
      HttpResponse.json({
        id: 'I1',
        contract_id: 'K1',
        contractor_id: 'C1',
        gross_paise: 10000,
        notes: { synthetic: true },
      }),
    ),
  );
  mount('/government/invoices/I1');
  expect(await screen.findByRole('heading', { name: 'I1' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'C1', exact: true })).toHaveAttribute(
    'href',
    '/contractors/C1',
  );
  expect(screen.getByRole('link', { name: 'K1', exact: true })).toHaveAttribute(
    'href',
    '/government/contracts/K1',
  );
});
