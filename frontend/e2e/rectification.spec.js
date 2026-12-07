import { expect, test } from '@playwright/test';
import { readFile, writeFile } from 'node:fs/promises';

test('synthetic upload runs the persistent worker and supports scoped review/export', async ({
  page,
}) => {
  test.skip(
    process.env.E2E_RECTIFICATION_WRITES !== '1',
    'Requires explicit isolated local workflow authorization',
  );
  test.setTimeout(180000);
  page.setDefaultTimeout(10000);
  const endpoint = 'http://127.0.0.1:18000/api';
  const original = JSON.parse(
    await readFile('../.local/final-completion/original-browser-settings.json', 'utf8'),
  ).active_dataset_id.value;
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_EMAIL);
  await page.getByLabel('Password', { exact: true }).fill(process.env.E2E_PASSWORD);
  const pending = page.waitForResponse(
    (r) => r.url().endsWith('/api/auth/login') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const headers = { Authorization: `Bearer ${(await (await pending).json()).access_token}` };
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible();
  let report = {};
  try {
    try {
      report = JSON.parse(
        await readFile('../.local/final-completion/populated-explorer.json', 'utf8'),
      );
    } catch {
      /* First run creates its isolated fixture. */
    }
    if (report.dataset_id && report.synthetic_transactions === 8) {
      const selection = await page.request.post(
        `${endpoint}/v1/ecosystem/selection/${report.dataset_id}`,
        { headers, data: {} },
      );
      expect(selection.ok()).toBeTruthy();
    } else {
      const csv =
        'transaction_id,date,agency,scheme,vendor,district,amount,sanctioned_amount\n' +
        Array.from(
          { length: 8 },
          (_, i) =>
            `AUDIT-TX-${i},2026-01-${String(i + 1).padStart(2, '0')},Synthetic Audit Agency,Synthetic Audit Scheme,Synthetic Audit Vendor,Synthetic Audit District,${i === 7 ? '99999.29' : `${100 + i}.29`},999999`,
        ).join('\n');
      const upload = await page.request.post(`${endpoint}/datasets/upload?confirm_replace=true`, {
        headers,
        multipart: {
          file: {
            name: 'synthetic-rectification-browser.csv',
            mimeType: 'text/csv',
            buffer: Buffer.from(csv),
          },
        },
      });
      expect(upload.status()).toBe(201);
      const result = await upload.json();
      report = {
        dataset_id: result.dataset_id,
        job_id: result.analysis_job.job_id,
        synthetic_transactions: 8,
        stages: ['uploaded'],
      };
      await writeFile(
        '../.local/final-completion/populated-explorer.json',
        JSON.stringify(report, null, 2),
      );
    }
    await expect
      .poll(
        async () =>
          (
            await (
              await page.request.get(`${endpoint}/models/jobs/${report.job_id}`, { headers })
            ).json()
          ).status,
        { timeout: 120000 },
      )
      .toBe('completed');
    const job = await (
      await page.request.get(`${endpoint}/models/jobs/${report.job_id}`, { headers })
    ).json();
    expect(Object.keys(job.model_runs).sort()).toEqual(['dif', 'eif', 'if']);
    report.model_runs = job.model_runs;
    report.stages.push('all-three-worker-models-completed');
    await writeFile(
      '../.local/final-completion/populated-explorer.json',
      JSON.stringify(report, null, 2),
    );
    await page.goto('/anomalies');
    await expect(page.locator('tbody tr')).toHaveCount(8);
    await page.getByRole('combobox', { name: 'Model', exact: true }).selectOption('eif');
    await page.getByText('Dates, amounts and geography', { exact: true }).click();
    await page.getByLabel('Agency', { exact: true }).fill('Synthetic Audit Agency');
    await page.getByLabel('Minimum amount (INR)').fill('500');
    await page.getByRole('button', { name: 'Apply filters', exact: true }).click();
    await expect(page.locator('tbody tr')).toHaveCount(1);
    await expect(page.getByRole('link', { name: 'AUDIT-TX-7', exact: true })).toBeVisible();
    expect(new URL(page.url()).searchParams.get('model')).toBe('eif');
    const downloadPromise = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Export matching CSV', exact: true }).click();
    const download = await downloadPromise;
    const text = await readFile(await download.path(), 'utf8');
    expect(text).toContain('AUDIT-TX-7');
    expect(text).toContain(job.model_runs.eif);
    expect(text.trim().split(/\r?\n/)).toHaveLength(2);
    report.stages.push('combined-filters-and-full-matching-csv');
    await page.getByRole('link', { name: 'AUDIT-TX-7', exact: true }).click();
    await expect(
      page.getByRole('heading', { name: 'Payment evidence', exact: true }),
    ).toBeVisible();
    expect(new URL(page.url()).searchParams.get('run_id')).toBe(job.model_runs.eif);
    await page.getByRole('combobox', { name: 'Status', exact: true }).selectOption('Escalated');
    await page
      .getByLabel('Review note')
      .fill('Synthetic browser audit only: check supplied approval records.');
    await page.getByRole('button', { name: 'Record decision', exact: true }).click();
    await expect(page.getByText(/recorded in the audit trail/)).toBeVisible();
    await page.getByRole('link', { name: 'Back to review queue', exact: true }).click();
    await expect(page.getByRole('link', { name: 'AUDIT-TX-7', exact: true })).toBeVisible();
    await expect(page.locator('tbody')).toContainText('Escalated');
    report.stages.push('selected-eif-version-review-and-back-navigation');
    await page.screenshot({
      path: '../.local/final-completion/populated-explorer.png',
      fullPage: true,
    });
    await writeFile(
      '../.local/final-completion/populated-explorer.json',
      JSON.stringify(report, null, 2),
    );
  } finally {
    // Reserve cleanup time even when the assertion budget is exhausted.
    test.setTimeout(test.info().timeout + 15000);
    const restored = await page.request.post(`${endpoint}/v1/ecosystem/selection/${original}`, {
      headers,
      data: {},
    });
    expect(restored.ok()).toBeTruthy();
  }
});
