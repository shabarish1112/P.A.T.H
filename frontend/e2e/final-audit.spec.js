import { expect, test } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';

const government = [
  'contractors',
  'agencies',
  'projects',
  'tenders',
  'contracts',
  'invoices',
  'transactions',
  'measurements',
  'inspections',
  'persons',
  'schemes',
  'budgets',
  'funds',
  'credentials',
  'financials',
  'ownership',
  'bids',
  'payments',
  'timeline',
  'geography',
  'departments',
  'allocations',
];
const financial = [
  'expenditure',
  'budgets',
  'fund-flow',
  'contractors',
  'procurement',
  'project-performance',
  'payments',
  'reconciliation',
  'relationships',
  'risk',
  'data-quality',
];
const routes = [
  '/',
  '/datasets',
  '/transactions',
  '/profiles/vendors',
  '/profiles/agencies',
  '/control',
  '/anomalies',
  '/investigation',
  '/analytics',
  '/queue',
  '/admin',
  '/change-password',
  '/compliance',
  '/documents',
  '/investigations',
  ...government.map((k) => `/government/${k}`),
  ...financial.map((k) => `/intelligence/${k}`),
  '/forensics/alerts',
  '/forensics/models',
  '/forensics/research',
];

test('read-only route and viewport audit against the preserved local database', async ({
  page,
}) => {
  test.setTimeout(600000);
  test.skip(!process.env.E2E_EMAIL || !process.env.E2E_PASSWORD, 'Private local account required');
  const folder = '../.local/final-completion';
  await mkdir(folder, { recursive: true });
  const report = { routes: [], viewports: [], pageErrors: [], httpErrors: [] };
  page.on('pageerror', (error) => report.pageErrors.push(error.message));
  page.on('response', (response) => {
    if (response.url().includes('/api/') && response.status() >= 400)
      report.httpErrors.push({ path: new URL(response.url()).pathname, status: response.status() });
  });
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_EMAIL);
  await page.getByLabel('Password', { exact: true }).fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible({
    timeout: 30000,
  });
  async function inspect(route, width, screenshot) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(route);
    await expect(page.locator('main').first()).toBeVisible();
    await expect(page.locator('.async-state[aria-busy="true"]')).toHaveCount(0, { timeout: 45000 });
    const state = await page.evaluate(() => ({
      title: document.querySelector('main h1,main h2')?.textContent,
      overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      error: [...document.querySelectorAll('main [role="alert"]')].map((n) => n.textContent),
      headings: [...document.querySelectorAll('main h1, main h2')].map((n) => n.textContent),
    }));
    if (screenshot)
      await page.screenshot({
        path: `${folder}/${screenshot}.png`,
        fullPage: true,
        mask: [page.locator('.account-card')],
      });
    return { route, width, ...state, screenshot };
  }
  for (const [index, route] of routes.entries())
    report.routes.push(await inspect(route, 1440, `route-${index}`));
  for (const width of [320, 390, 768, 1024, 1280, 1440, 1920]) {
    for (const route of ['/', '/anomalies', '/datasets', '/investigations'])
      report.viewports.push(
        await inspect(route, width, `${route.replaceAll('/', '') || 'overview'}-${width}`),
      );
  }
  await writeFile(`${folder}/read-only-audit.json`, JSON.stringify(report, null, 2));
  expect(report.pageErrors).toEqual([]);
  expect(report.routes.filter((row) => row.overflow)).toEqual([]);
  expect(report.viewports.filter((row) => row.overflow)).toEqual([]);
});
