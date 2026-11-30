import { expect, test } from '@playwright/test';

test('locked diagnostics, validation workload and missed-payment evidence', async ({ page }) => {
  test.setTimeout(120000);
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_EMAIL);
  await page.getByLabel('Password').fill(process.env.E2E_PASSWORD);
  const authentication = page.waitForResponse(
    (r) => r.url().endsWith('/api/auth/login') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const headers = { Authorization: `Bearer ${(await (await authentication).json()).access_token}` };
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible({
    timeout: 30000,
  });
  await page.goto('/forensics/lab');
  await expect(
    page.getByRole('heading', { name: 'Detection diagnostics and locked research' }),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run locked research experiment' })).toBeDisabled();
  await page.getByText('Ground-truth coverage and label survival', { exact: true }).click();
  await expect(page.getByRole('table', { name: 'Label survival' })).toBeVisible();
  await page
    .getByText('Hyperparameters, feature ablation and validation comparison', { exact: true })
    .click();
  await expect(
    page.getByRole('table', { name: 'Validation experiments' }).locator('tbody tr'),
  ).toHaveCount(25);
  await page.getByText('Validation-only analyst capacity simulator', { exact: true }).click();
  await page.getByLabel('Normalized decision threshold').fill('0.5');
  const pending = page.waitForResponse(
    (r) => r.url().endsWith('/research/capacity') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Compute validation trade-off' }).click();
  const low = await (await pending).json();
  expect(low.scope).toBe('validation only');
  await expect(page.getByRole('table', { name: 'Actual validation trade-off' })).toBeVisible();
  await page.getByLabel('Normalized decision threshold').fill('0.95');
  const next = page.waitForResponse(
    (r) => r.url().endsWith('/research/capacity') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Compute validation trade-off' }).click();
  expect((await (await next).json()).alerts).toBeLessThanOrEqual(low.alerts);
  await page
    .getByText('Locked final evaluation, errors and readiness gates', { exact: true })
    .click();
  await expect(page.getByRole('table', { name: 'Research promotion checks' })).toBeVisible();
  await expect(
    page.getByText('Blocked; quality or coverage criteria failed', { exact: false }),
  ).toBeVisible();
  await page
    .locator('summary')
    .filter({ hasText: /statistical \/ seed 42 .*test F1/ })
    .click();
  await page.screenshot({ path: '../.local/level4-1-diagnostics.png', fullPage: true });
  await page
    .getByRole('link', { name: /^RS-test-/ })
    .first()
    .click();
  await expect(page).toHaveURL(/\/forensics\/research-record\/RS-test-/);
  await expect(
    page.getByRole('heading', { name: 'Controlled research payment evidence' }),
  ).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Stored benchmark evidence' })).toBeVisible();
  await expect(page.locator('pre.research-record')).toContainText('amount_paise');
  await expect(page.getByRole('link', { name: /^Contractor context:/ })).toBeVisible();
  await page.screenshot({ path: '../.local/level4-1-research-record.png', fullPage: true });
  const evidencePath = new URL(page.url()).pathname;
  await page.getByRole('link', { name: /^Contractor context:/ }).click();
  await expect(page.getByRole('heading', { name: 'Business and historical context' })).toBeVisible({
    timeout: 15000,
  });
  await page.goto(evidencePath);
  await page.getByRole('link', { name: /^Project context:/ }).click();
  await expect(page.getByRole('heading', { name: 'Business and historical context' })).toBeVisible({
    timeout: 15000,
  });
  const base = 'http://127.0.0.1:18000/api/v1';
  const registry = await (await page.request.get(base + '/forensics/models', { headers })).json();
  const unqualified = registry.items.find((model) => !model.promotion_eligible);
  expect(unqualified).toBeTruthy();
  expect(
    (
      await page.request.post(`${base}/forensics/models/${unqualified.id}/activate`, {
        headers,
        data: {},
      })
    ).status(),
  ).toBe(409);
  expect(
    (await page.request.post(base + '/research/experiments', { headers, data: {} })).status(),
  ).toBe(409);
  const original = '39030076-9e22-4f97-9d16-ff4b0f186be1';
  const baseline = 'cb84a287-fcb9-41c7-acda-c9e274204484';
  try {
    expect(
      (
        await page.request.post(`${base}/ecosystem/selection/${baseline}`, { headers, data: {} })
      ).ok(),
    ).toBeTruthy();
    const isolated = await (await page.request.get(base + '/research/status', { headers })).json();
    expect(isolated.benchmarks).toHaveLength(0);
    expect(isolated.diagnostics).toBeNull();
    expect(
      (
        await page.request.get(base + '/research/records/' + evidencePath.split('/').pop(), {
          headers,
        })
      ).status(),
    ).toBe(404);
  } finally {
    expect(
      (
        await page.request.post(`${base}/ecosystem/selection/${original}`, { headers, data: {} })
      ).ok(),
    ).toBeTruthy();
  }
});
