import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { afterEach, expect, it } from 'vitest';
import { ResearchDiagnostics } from '../src/components/ResearchDiagnostics';
import { server } from './testServer';

afterEach(cleanup);
const benchmark = {
  id: 'path-research-benchmark-v1',
  status: 'staged',
  source_dataset_id: 'source',
  configuration_checksum: 'sealed',
};
const candidate = {
  id: 'c'.repeat(64),
  algorithm: 'if',
  feature_group: 'combined',
  seed: 42,
  training_seconds: 0.1,
  validation: { precision: 0.5, recall: 0.5, f1: 0.5, average_precision: 0.5, threshold: 0.7 },
};
function mount(status, experiments = { items: [], report: null }) {
  server.use(
    http.get('/api/v1/research/status', () => HttpResponse.json(status)),
    http.get('/api/v1/research/experiments', () => HttpResponse.json(experiments)),
  );
  render(
    <MemoryRouter>
      <ResearchDiagnostics />
    </MemoryRouter>,
  );
}

it('presents empty states and can request the protected diagnostic', async () => {
  let requested = false;
  server.use(
    http.post('/api/v1/research/diagnose', () => {
      requested = true;
      return HttpResponse.json({ status: 'original diagnostic preserved' });
    }),
  );
  mount({ benchmarks: [], jobs: [] });
  fireEvent.click(
    await screen.findByRole('button', { name: 'Audit original zero-recall benchmark' }),
  );
  await waitFor(() => expect(requested).toBe(true));
  expect(await screen.findByRole('status')).toHaveTextContent('original diagnostic preserved');
  expect(screen.getByText(/No staged research benchmark is available/)).toBeInTheDocument();
});

it('shows measured survival and missing feature quality without claiming normality', async () => {
  mount({
    benchmarks: [],
    jobs: [],
    diagnostics: {
      ground_truth: {
        scenario_records: 1000,
        unique_positive_transactions: 1000,
        duplicates: 0,
        categories: { unusual_hour: 1000 },
      },
      survival: { sampled_original_evaluation: 6, excluded_by_sampling: 994 },
      models: [],
      confirmed: ['The model schema lacks processing hour.'],
      feature_quality: {
        train: {
          features: {
            certified_ratio: {
              observations: 300,
              missing_fraction: 1,
              cardinality: 0,
              constant: true,
            },
          },
          high_correlations: [],
        },
      },
    },
  });
  fireEvent.click(await screen.findByText('Ground-truth coverage and label survival'));
  expect(await screen.findByText('994')).toBeInTheDocument();
  expect(screen.getByText('The model schema lacks processing hour.')).toBeInTheDocument();
  fireEvent.click(screen.getByText('Feature quality and historical availability'));
  expect(screen.getByRole('table', { name: 'Research feature quality' })).toBeInTheDocument();
});

it('submits only the declared validation experiment configuration', async () => {
  let body;
  server.use(
    http.post('/api/v1/research/experiments', async ({ request }) => {
      body = await request.json();
      return HttpResponse.json({ status: 'queued' }, { status: 202 });
    }),
  );
  mount({ benchmarks: [benchmark], jobs: [] });
  fireEvent.click(await screen.findByRole('button', { name: 'Run locked research experiment' }));
  await waitFor(() => expect(body?.seeds).toEqual([42, 77, 113]));
  expect(body.objective).toBe('balanced');
  expect(body).not.toHaveProperty('test_threshold');
});

it('computes the simulator from validation scores and prevents tuning consumed holdout', async () => {
  let body;
  server.use(
    http.post('/api/v1/research/capacity', async ({ request }) => {
      body = await request.json();
      return HttpResponse.json({
        observations: 100,
        alerts: 20,
        estimated_review_days: 2,
        threshold: 0.7,
        precision: 0.5,
        recall: 0.5,
        f1: 0.5,
        false_positive: 10,
        false_negative: 10,
        alerts_per_thousand: 200,
      });
    }),
  );
  mount(
    { benchmarks: [{ ...benchmark, selection_frozen: { frozen: true } }], jobs: [] },
    { items: [candidate], report: null },
  );
  expect(
    await screen.findByRole('button', { name: 'Run locked research experiment' }),
  ).toBeDisabled();
  fireEvent.click(screen.getByText('Validation-only analyst capacity simulator'));
  fireEvent.change(await screen.findByLabelText('Normalized decision threshold'), {
    target: { value: '.7' },
  });
  fireEvent.change(screen.getByLabelText('Daily analyst capacity'), { target: { value: '10' } });
  fireEvent.click(screen.getByRole('button', { name: 'Compute validation trade-off' }));
  expect(
    await screen.findByRole('table', { name: 'Actual validation trade-off' }),
  ).toBeInTheDocument();
  expect(body).toEqual({ candidate_id: candidate.id, threshold: 0.7, daily_capacity: 10 });
  expect(
    screen.getByText('Validation-only analyst capacity simulator').closest('details'),
  ).toHaveAttribute('open');
});

it('exposes a failed gate and links actual false-negative records', async () => {
  const model = {
    candidate_id: candidate.id,
    algorithm: 'if',
    seed: 42,
    feature_group: 'combined',
    metrics: { f1: 0.5, precision: 0.5, recall: 0.5, average_precision: 0.5 },
    failures: {
      false_negative: [{ entity_id: 'RS-test-1', category: 'historical_amount', score: 0.2 }],
      false_positive: [],
    },
  };
  mount(
    { benchmarks: [benchmark], jobs: [] },
    {
      items: [candidate],
      report: {
        notice: 'Controlled synthetic only',
        selection: { primary_candidate_id: candidate.id },
        primary_result: { promotion_gate: { passed: false } },
        population: { test: { observations: 300, positive: 20, groups: 100 } },
        final_models: [model],
        deterministic_rules: { f1: 0.5 },
        equal_weight_ensemble: { f1: 0.4 },
        hybrid_rules_plus_ml: { f1: 0.6 },
        generalization: { status: 'not established', notice: 'No unseen-template claim' },
      },
    },
  );
  fireEvent.click(await screen.findByText('Locked final evaluation, errors and readiness gates'));
  expect(
    await screen.findByText(/Blocked; quality or coverage criteria failed/),
  ).toBeInTheDocument();
  fireEvent.click(screen.getByText(/if \/ seed 42/));
  expect(screen.getByRole('link', { name: 'RS-test-1' })).toHaveAttribute(
    'href',
    '/forensics/research-record/RS-test-1',
  );
});
