import { expect, test } from '@playwright/test';

test('published lifecycle, case history and authorized synthetic documents', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_EMAIL);
  await page.getByLabel('Password').fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible();
  await page.goto('/contractors/SYN-CON-1?as_of=2017-03-31');
  await page.getByText('Historical business state and comparison', { exact: true }).click();
  await page.getByLabel('Compare with date').fill('2022-03-31');
  await expect(page.getByText('ownership · Changed', { exact: true })).toBeVisible();
  await page.screenshot({ path: '../.local/closure-history.png', fullPage: true });
  await page.goto('/compliance?contractor_id=SYN-CON-0');
  await expect(page.getByRole('heading', { name: 'Dataset compliance snapshot' })).toBeVisible();
  await page
    .getByRole('link', { name: 'Synthetic verification follow-up for SYN-CON-0', exact: true })
    .click();
  await expect(page.getByRole('heading', { name: 'Revision history', exact: true })).toBeVisible();
  await page.goto('/compliance');
  await page.getByLabel('Title', { exact: true }).fill('Synthetic browser review');
  await page.getByLabel('Contractor ID', { exact: true }).last().fill('SYN-CON-0');
  await page
    .getByLabel('Observation', { exact: true })
    .fill('Browser verification of the simulated review workflow');
  const created = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/governance/cases') && response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Save new revision', exact: true }).click();
  const record = await (await created).json();
  await page.goto(`/compliance/${record.id}`);
  await page
    .getByLabel('Reason', { exact: true })
    .fill('Browser verification: assign simulated observation');
  await page.getByRole('button', { name: 'Save new revision', exact: true }).click();
  await expect(page.getByRole('heading', { name: /assigned.*Revision 2/ })).toBeVisible();
  await page.screenshot({ path: '../.local/closure-case.png', fullPage: true });
  await page.goto('/documents?contractor_id=SYN-CON-0');
  await page
    .getByRole('link', { name: 'Synthetic financial statement 2011-12', exact: true })
    .click();
  await expect(
    page.getByText(/SYNTHETIC DEMONSTRATION — NOT AN OFFICIAL GOVERNMENT DOCUMENT/),
  ).toBeVisible();
  await expect(
    page.getByRole('button', { name: 'Download synthetic document', exact: true }),
  ).toBeVisible();
  await page.screenshot({ path: '../.local/closure-document.png', fullPage: true });
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download synthetic document', exact: true }).click();
  expect((await download).suggestedFilename()).toBe('synthetic-document.txt');
});
