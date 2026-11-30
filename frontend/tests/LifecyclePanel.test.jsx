import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it } from 'vitest';
import { LifecyclePanel } from '../src/components/LifecyclePanel';
import { server } from './testServer';

afterEach(cleanup);
it('compares stored business evidence with readable ownership and financial values', async () => {
  server.use(
    http.get('/api/v1/governance/contractors/C1/lifecycle', ({ request }) => {
      const compare = new URL(request.url).searchParams.get('compare_to');
      const states = {
        ownership: { payload: { owners: [{ person_id: 'P1', basis_points: 7000 }] } },
        financial_capacity: {
          payload: { assets_paise: 10000, source_financial_statement_id: 'F1' },
        },
        operations: {
          payload: { state_ids: ['S1', 'S2'], condition: 'under_review', optional: null },
        },
        equipment: null,
      };
      return HttpResponse.json({
        current: { states, reasons: [] },
        comparison: compare ? { states: {} } : null,
        changed_sections: compare ? ['ownership'] : [],
        policy_note: 'Synthetic policy assumptions',
      });
    }),
  );
  render(
    <MemoryRouter>
      <LifecyclePanel identity="C1" asOf="2020-01-01" knownAsOf="2021-01-01" />
    </MemoryRouter>,
  );
  fireEvent.click(screen.getByText('Historical business state and comparison'));
  expect(await screen.findByText(/70% ownership/)).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'F1' })).toHaveAttribute(
    'href',
    '/government/financials/F1',
  );
  expect(screen.getByText('S1, S2')).toBeInTheDocument();
  expect(screen.getByText('under review')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Compare with date'), { target: { value: '2018-01-01' } });
  expect(await screen.findByText('ownership · Changed')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Compare with date'), { target: { value: '' } });
  expect(await screen.findByText('ownership')).toBeInTheDocument();
});
