import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it } from 'vitest';
import IntelligenceProfile from '../src/pages/IntelligenceProfile';
import { server } from './testServer';

afterEach(cleanup);
it('loads a historical contractor and follows canonical project and agency links', async () => {
  server.use(
    http.get('/api/v1/governance/contractors/C1/lifecycle', () =>
      HttpResponse.json({
        current: { states: {}, reasons: ['No published evidence'] },
        changed_sections: [],
      }),
    ),
    http.get('/api/v1/ecosystem/profile/contractors/C1', () =>
      HttpResponse.json({
        dataset_id: 'national',
        entity: { id: 'C1', name: 'Synthetic Contractor' },
        metrics: { paid_paise: 123400 },
        regions: [],
        counts: {},
      }),
    ),
    http.get('/api/v1/ecosystem/projects', ({ request }) => {
      expect(new URL(request.url).searchParams.get('contractor_id')).toBe('C1');
      expect(new URL(request.url).searchParams.has('after')).toBe(false);
      return HttpResponse.json({
        items: [{ id: 'P1', name: 'Synthetic project', agency_id: 'A1' }],
        next_cursor: null,
      });
    }),
    http.get('/api/v1/ecosystem/credentials', () =>
      HttpResponse.json({ items: [], next_cursor: null }),
    ),
  );
  render(
    <MemoryRouter initialEntries={['/contractors/C1']}>
      <Routes>
        <Route path="/contractors/:identity" element={<IntelligenceProfile kind="contractors" />} />
      </Routes>
    </MemoryRouter>,
  );
  expect(await screen.findByRole('heading', { name: 'Synthetic Contractor' })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Historical date'), { target: { value: '2018-03-31' } });
  fireEvent.click(screen.getByRole('button', { name: 'Projects', exact: true }));
  expect(await screen.findByRole('link', { name: 'Synthetic project' })).toHaveAttribute(
    'href',
    '/projects/P1?as_of=2018-03-31',
  );
  expect(screen.getByRole('link', { name: 'A1' })).toHaveAttribute(
    'href',
    '/agencies/A1?as_of=2018-03-31',
  );
  fireEvent.click(screen.getByRole('button', { name: 'Identity and credentials' }));
  expect(await screen.findByText(/No supporting records/)).toBeInTheDocument();
});
