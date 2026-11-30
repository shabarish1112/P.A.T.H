import { expect, test } from '@playwright/test';
import { randomUUID } from 'node:crypto';

test('national profiles, history, financial traceability and rollback', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_EMAIL);
  await page.getByLabel('Password').fill(process.env.E2E_PASSWORD);
  const login = page.waitForResponse(
    (r) => r.url().includes('/api/auth/login') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const headers = { Authorization: `Bearer ${(await (await login).json()).access_token}` };
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible();
  const options = await (
    await page.request.get('http://127.0.0.1:18000/api/v1/ecosystem/selection/options', { headers })
  ).json();
  const national = options.active_dataset_id;
  const summary = await (
    await page.request.get('http://127.0.0.1:18000/api/v1/ecosystem/dashboard/summary', { headers })
  ).json();
  expect(summary.metrics.transactions).toBe(200000);
  const legacySummary = await (
    await page.request.get('http://127.0.0.1:18000/api/analytics/summary', { headers })
  ).json();
  expect(legacySummary.total_transactions.value).toBe(200000);
  expect(legacySummary.total_disbursed_paise.value).toBe(summary.metrics.disbursements_paise);
  const multi = await (
    await page.request.get(
      'http://127.0.0.1:18000/api/v1/ecosystem/profile/contractors/SYN-CON-85',
      { headers },
    )
  ).json();
  expect(multi.regions.length).toBeGreaterThan(1);
  expect(summary.regions.length).toBeGreaterThanOrEqual(36);
  const regionalProjects = await (
    await page.request.get(
      'http://127.0.0.1:18000/api/v1/ecosystem/projects?state_id=PATH-GEO-11&limit=1',
      { headers },
    )
  ).json();
  const district = regionalProjects.items[0].district_id;
  await page.goto(`/government/geography/${district}`);
  await page
    .getByRole('navigation', { name: 'Related records' })
    .getByRole('link', { name: 'projects', exact: true })
    .click();
  await page
    .getByRole('link', { name: /^Synthetic .* project/ })
    .first()
    .click();
  await expect(page).toHaveURL(/\/projects\/SYN-PRJ-/);
  await page
    .getByRole('link', { name: /^SYN-CON-/ })
    .first()
    .click();
  await expect(page).toHaveURL(/\/contractors\/SYN-CON-/);
  await page.goto('/contractors/SYN-CON-0');
  await expect(page.getByRole('heading', { name: 'Synthetic Contractor 00000' })).toBeVisible();
  await page.getByRole('button', { name: 'Identity and credentials', exact: true }).click();
  await expect(page.getByRole('link', { name: 'SYN-CRED-0', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Timeline', exact: true }).click();
  await expect(page.getByRole('link', { name: 'events:SYN-EVT-0', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Financial statements', exact: true }).click();
  await expect(page.getByRole('link', { name: 'SYN-FIN-0-2011', exact: true })).toBeVisible();
  await page.goto('/contractors/SYN-CON-0?as_of=2018-03-31&known_as_of=2018-03-31');
  await expect(
    page.getByText('version number', { exact: true }).locator('..').locator('dd'),
  ).toHaveText('1');
  await page.screenshot({ path: 'test-results/level2-historical-profile.png', fullPage: true });
  await page.goto('/transactions');
  await page.getByRole('link', { name: 'SYN-TX-0', exact: true }).click();
  await page.getByRole('link', { name: 'Payment and procurement records', exact: true }).click();
  await page.getByRole('link', { name: 'SYN-INV-0', exact: true }).click();
  await page.getByRole('link', { name: 'SYN-CTR-0', exact: true }).click();
  await page.getByRole('link', { name: 'SYN-PRJ-0', exact: true }).click();
  await expect(page).toHaveURL(/\/projects\/SYN-PRJ-0/);
  await page
    .getByRole('link', { name: /^SYN-AG-/ })
    .first()
    .click();
  await expect(page).toHaveURL(/\/agencies\/SYN-AG-/);
  await page.goto('/government/contractors');
  await page.getByLabel('Search all registries (at least two characters)').check();
  await page.getByLabel('Search records').fill('SYN-CON-0');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(
    page.getByRole('link', { name: 'Synthetic Contractor 00000', exact: true }),
  ).toBeVisible();
  await page.goto('/');
  await page.getByLabel('Active dataset').selectOption('cb84a287-fcb9-41c7-acda-c9e274204484');
  await expect(page.getByLabel('Active dataset')).toHaveValue(
    'cb84a287-fcb9-41c7-acda-c9e274204484',
  );
  const baselineQuality = await (
    await page.request.get('http://127.0.0.1:18000/api/v1/ecosystem/quality', { headers })
  ).json();
  expect(baselineQuality.id).toBe('cb84a287-fcb9-41c7-acda-c9e274204484');
  expect(baselineQuality.manifest.collections.government_organizations.count).toBe(95);
  await page.getByLabel('Active dataset').selectOption(national);
  await expect(page.getByLabel('Active dataset')).toHaveValue(national);
  const nationalQuality = await (
    await page.request.get('http://127.0.0.1:18000/api/v1/ecosystem/quality', { headers })
  ).json();
  expect(nationalQuality.id).toBe(national);
  expect(nationalQuality.manifest.collections.government_organizations.count).toBe(716);
  expect(
    (
      await page.request.get('http://127.0.0.1:18000/api/v1/ecosystem/anomaly_ground_truth', {
        headers,
      })
    ).status(),
  ).toBe(404);
  await page.screenshot({ path: 'test-results/level2-national-dashboard.png', fullPage: true });
  const analystEmail = `level2-analyst-${Date.now()}@example.com`;
  const analystPassword = `Level2-${randomUUID()}`; // pragma: allowlist secret - generated per test
  const created = await page.request.post('http://127.0.0.1:18000/api/users', {
    headers,
    data: { email: analystEmail, password: analystPassword, role: 'analyst' },
  });
  expect(created.status()).toBe(201);
  const analystLogin = await page.request.post('http://127.0.0.1:18000/api/auth/login', {
    form: { username: analystEmail, password: analystPassword },
  });
  const analystHeaders = { Authorization: `Bearer ${(await analystLogin.json()).access_token}` };
  expect(
    (
      await page.request.post(`http://127.0.0.1:18000/api/v1/ecosystem/selection/${national}`, {
        headers: analystHeaders,
        data: {},
      })
    ).status(),
  ).toBe(403);
  expect([403, 404]).toContain(
    (
      await page.request.get('http://127.0.0.1:18000/api/v1/ecosystem/anomaly_ground_truth', {
        headers: analystHeaders,
      })
    ).status(),
  );
  expect(
    (await page.request.get('http://127.0.0.1:18000/api/v1/ecosystem/contractors')).status(),
  ).toBe(401);
});
