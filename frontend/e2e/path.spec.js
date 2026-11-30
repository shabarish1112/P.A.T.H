import { fileURLToPath } from 'node:url';
import { expect, test } from '@playwright/test';

const email = process.env.E2E_EMAIL;
const password = process.env.E2E_PASSWORD;

test.beforeEach(async ({ page }) => {
  if (!email || !password) throw new Error('E2E_EMAIL and E2E_PASSWORD are required');
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible();
});

test('admin research workflow', async ({ page }) => {
  test.setTimeout(180_000);
  const nav = page.getByRole('navigation', { name: 'Page navigation' });
  await nav.getByRole('link', { name: 'Datasets', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Dataset Management' })).toBeVisible();
  const upload = page
    .locator('section')
    .filter({ has: page.getByRole('heading', { name: 'Upload dataset', exact: true }) });
  await upload
    .getByLabel('CSV file')
    .setInputFiles(fileURLToPath(new URL('../../data/public_fund_demo.csv', import.meta.url)));
  await upload.getByLabel(/Confirm replacement/).check();
  await upload.getByRole('button', { name: 'Upload and validate' }).click();
  await expect(page.getByText(/accepted \/ \d+ received/)).toBeVisible({ timeout: 120_000 });

  await expect(page.getByText(/IF complete.*EIF complete.*DIF complete/)).toBeVisible({
    timeout: 120_000,
  });

  await nav.getByRole('link', { name: 'Anomaly Explorer', exact: true }).click();
  const firstRow = page.locator('tbody tr').first();
  await expect(firstRow).toBeVisible();
  await firstRow.getByRole('link').first().press('Enter');
  await expect(page.getByRole('heading', { name: 'Payment evidence' })).toBeVisible();
  await page.getByLabel('Status').selectOption('Escalated');
  await page.getByLabel('Review note').fill('E2E human validation action.');
  await page.getByRole('button', { name: 'Record decision' }).click();
  await expect(page.getByText(/recorded in the audit trail/)).toBeVisible();

  await nav.getByRole('link', { name: 'Access & Audit', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Access & Audit' })).toBeVisible();
  await expect(page.getByText('review.update')).toBeVisible();
  await page.getByRole('button', { name: 'Logout' }).click();
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
});

test('unauthorized route redirects to login', async ({ browser }) => {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto('/transactions');
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  await context.close();
});
