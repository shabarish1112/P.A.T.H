import { expect, test } from '@playwright/test';

test('financial scope, ledger and evidence stay connected', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_EMAIL);
  await page.getByLabel('Password').fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible();
  await page.goto('/intelligence/expenditure?financial_year=2024');
  await expect(page.getByRole('heading', { name: 'National expenditure' })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Expenditure ranking' })).toBeVisible();
  const ledger = page.getByRole('link', { name: 'Open equivalent scoped ledger' });
  await expect(ledger).toHaveAttribute('href', /financial_year=2024/);
  await ledger.click();
  await expect(page.getByRole('table')).toBeVisible();
  await page.goto('/intelligence/fund-flow?financial_year=2024');
  await expect(page.getByRole('heading', { name: 'Stored financial relationships' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Internal fund releases' })).toBeVisible();
  await page.screenshot({ path: '../.local/level3-financial-flow.png', fullPage: true });
});

test('financial modules expose real evidence and downloadable scope', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_EMAIL);
  await page.getByLabel('Password').fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible();
  for (const module of ['budgets', 'procurement', 'project-performance', 'payments', 'risk']) {
    await page.goto(`/intelligence/${module}?financial_year=2024&limit=3`);
    if (module === 'risk') {
      await expect(page.getByRole('heading', { name: 'Risk evidence coverage' })).toBeVisible();
    } else {
      await expect(page.getByRole('table', { name: 'Intelligence evidence' })).toBeVisible();
    }
    await expect(page.getByText('Could not load this data.')).toHaveCount(0);
  }
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download printable report' }).click();
  expect((await download).suggestedFilename()).toBe('synthetic-risk.html');
  await page.screenshot({ path: '../.local/level3-financial-risk.png', fullPage: true });
});
