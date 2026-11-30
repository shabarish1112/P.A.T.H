import { expect, test } from '@playwright/test';

const base = 'http://127.0.0.1:18000';
async function login(page) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_EMAIL);
  await page.getByLabel('Password').fill(process.env.E2E_PASSWORD);
  const response = page.waitForResponse(
    (r) => r.url().endsWith('/api/auth/login') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const token = (await (await response).json()).access_token;
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible();
  return { Authorization: `Bearer ${token}` };
}

test('research registry, evaluation, activation, inference and immutable human review', async ({
  page,
}) => {
  const headers = await login(page);
  await page.goto('/forensics/lab');
  await expect(page.getByRole('table', { name: 'Forensic model registry' })).toBeVisible();
  const models = (
    await (
      await page.request.get(base + '/api/v1/forensics/models?entity_type=transactions', {
        headers,
      })
    ).json()
  ).items;
  const model = models.find((row) => row.configuration.max_rows === 900 && row.algorithm === 'if');
  expect(model).toBeTruthy();
  const row = page.getByRole('row').filter({ hasText: model.id });
  await row.getByRole('button', { name: 'Evaluate labels' }).click();
  await expect(page.getByRole('status')).toBeVisible();
  await expect(row.getByRole('button', { name: 'Activate / rollback' })).toBeDisabled();
  const pending = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/models/${model.id}/inference`) &&
      response.request().method() === 'POST',
  );
  await row.getByRole('button', { name: 'Run inference' }).click();
  const job = await (await pending).json();
  await expect
    .poll(
      async () =>
        (
          await (
            await page.request.get(`${base}/api/v1/forensics/jobs/${job.id}`, { headers })
          ).json()
        ).status,
    )
    .toBe('completed');
  await row.getByRole('button', { name: 'Threshold preview' }).click();
  await page.getByLabel('Reason', { exact: true }).fill('Preview validation-only review workload');
  await page.getByRole('button', { name: 'Preview / apply threshold' }).click();
  await expect(page.getByText(/Preview only/)).toBeVisible();
  await page.goto(`/forensics/alerts?model_id=${model.id}`);
  await expect(page.getByRole('table', { name: 'Forensic alerts' })).toBeVisible();
  await page.getByRole('table', { name: 'Forensic alerts' }).getByRole('link').first().click();
  await expect(page.getByRole('table', { name: 'Supporting feature observations' })).toBeVisible();
  await page.getByLabel('Outcome').selectOption('under_review');
  await page
    .getByLabel('Evidence and reason')
    .fill('Browser verification: inspect stored invoice and contract before deciding');
  await page.getByRole('button', { name: 'Record validation revision' }).click();
  await expect(page.getByText(/Revision \d+: under_review/).last()).toBeVisible();
  await page.screenshot({ path: '../.local/level4-alert-investigation.png', fullPage: true });
});

test('training submits actual historical feature and model jobs from the browser', async ({
  page,
}) => {
  const headers = await login(page);
  await page.goto('/control');
  await page.getByRole('link', { name: 'Open forensic model laboratory' }).click();
  await page.getByLabel('Maximum sampled snapshots').fill('90');
  await page.getByLabel('Isolation trees').fill('8');
  const pending = page.waitForResponse(
    (response) =>
      response.url().endsWith('/forensics/jobs') && response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Generate, train, evaluate and register' }).click();
  const job = await (await pending).json();
  await expect
    .poll(
      async () =>
        (
          await (
            await page.request.get(`${base}/api/v1/forensics/jobs/${job.id}`, { headers })
          ).json()
        ).status,
      { timeout: 45000 },
    )
    .toBe('completed');
  await page.reload();
  await expect(page.getByRole('table', { name: 'Forensic model registry' })).toBeVisible();
  await page.screenshot({ path: '../.local/level4-model-laboratory.png', fullPage: true });
});

test('contractor forensic profile and historical ownership graph expose stored evidence', async ({
  page,
}) => {
  await login(page);
  await page.goto('/contractors/SYN-CON-0');
  await page.getByText('Forensic intelligence and human validation', { exact: true }).click();
  await expect(page.getByText(/recorded model detections for this contractor/)).toBeVisible();
  await page.getByRole('link', { name: 'Inspect historical relationships' }).click();
  await expect(page.getByRole('table', { name: 'Historical graph edges' })).toBeVisible();
  await expect(
    page.getByRole('img', { name: 'Evidence-backed historical contractor relationship graph' }),
  ).toBeVisible();
  await page.screenshot({ path: '../.local/level4-historical-graph.png', fullPage: true });
});

test('dataset switches isolate forensic records and restore the original selection', async ({
  page,
}) => {
  const headers = await login(page);
  const options = await (
    await page.request.get(base + '/api/v1/ecosystem/selection/options', { headers })
  ).json();
  const original = options.active_dataset_id;
  const baseline = options.items.find(
    (item) => item.dataset_id === 'cb84a287-fcb9-41c7-acda-c9e274204484',
  ).dataset_id;
  try {
    const switched = page.waitForResponse(
      (response) =>
        response.url().endsWith(`/selection/${baseline}`) && response.request().method() === 'POST',
    );
    await page.getByLabel('Active dataset').selectOption(baseline);
    expect((await switched).status()).toBe(200);
    await expect
      .poll(
        async () =>
          (
            await (
              await page.request.get(base + '/api/v1/ecosystem/selection/options', { headers })
            ).json()
          ).active_dataset_id,
      )
      .toBe(baseline);
    await page.goto('/forensics/alerts');
    await expect(page.getByText(/0 detections in the selected scope/)).toBeVisible();
    expect(
      (await (await page.request.get(base + '/api/v1/forensics/models', { headers })).json()).items,
    ).toHaveLength(0);
  } finally {
    await page.request.post(`${base}/api/v1/ecosystem/selection/${original}`, {
      headers,
      data: {},
    });
  }
  await page.goto('/forensics/lab');
  await expect(page.getByRole('table', { name: 'Forensic model registry' })).toBeVisible();
});
