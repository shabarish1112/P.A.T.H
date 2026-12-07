import { readFile, writeFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';

const base = 'http://127.0.0.1:18000/api/v1';
async function login(page, email, password) {
  await expect
    .poll(async () => (await page.request.get('http://127.0.0.1:18000/health')).status())
    .toBe(200);
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  const pending = page.waitForResponse(
    (r) => r.url().endsWith('/api/auth/login') && r.request().method() === 'POST',
    { timeout: 30000 },
  );
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const response = await pending;
  expect(response.ok()).toBeTruthy();
  const token = (await response.json()).access_token;
  await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible({
    timeout: 30000,
  });
  return { Authorization: `Bearer ${token}` };
}

async function action(page, tab, command, fields = {}) {
  await page.getByRole('button', { name: tab, exact: true }).click();
  await page.getByRole('combobox', { name: /^Action/ }).selectOption(command);
  for (const [name, value] of Object.entries(fields)) {
    const control = page.locator('.investigation-form').getByLabel(name);
    if (await control.evaluate((node) => node.tagName === 'SELECT'))
      await control.selectOption(value);
    else await control.fill(value);
  }
  await page
    .getByLabel('Reason or observation')
    .fill('Synthetic browser verification: inspect documented financial and source evidence.');
  const pending = page.waitForResponse(
    (r) => r.url().endsWith('/commands') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Save immutable revision' }).click();
  const response = await pending;
  const result = await response.json();
  expect(response.ok(), JSON.stringify(result)).toBeTruthy();
  await expect(page.getByText(new RegExp(`revision ${result.revision} ·`))).toBeVisible();
  return result;
}

async function advance(page, headers, caseId, status) {
  const row = await (
    await page.request.get(`${base}/investigations/${caseId}`, { headers })
  ).json();
  if (row.status === status) return;
  if (row.transitions.includes(status)) {
    await action(page, 'Overview', 'transition', { 'Next lifecycle stage': status });
  } else {
    const sequence = [
      'observation_received',
      'preliminary_review',
      'case_opened',
      'investigator_assigned',
      'evidence_collection',
      'financial_analysis',
      'response_requested',
      'response_received',
      'findings_drafted',
      'supervisory_review',
      'decision_recorded',
      'corrective_action',
      'closed',
    ];
    expect(sequence.indexOf(row.status)).toBeGreaterThan(sequence.indexOf(status));
  }
}

test('A-J: independent supervised investigation, custody, recovery, exports and denial', async ({
  page,
  browser,
}) => {
  test.setTimeout(240000);
  page.setDefaultTimeout(15000);
  page.on('pageerror', (error) => {
    throw error;
  });
  const fixture = JSON.parse(await readFile('../.local/level5-browser-fixture.json', 'utf8'));
  const accounts = JSON.parse(await readFile('../.local/level5-test-credentials.json', 'utf8'));
  const headers = await login(page, process.env.E2E_EMAIL, process.env.E2E_PASSWORD);
  const original = '39030076-9e22-4f97-9d16-ff4b0f186be1';
  const investigatorContext = await browser.newContext({ baseURL: process.env.E2E_BASE_URL });
  const readerContext = await browser.newContext({ baseURL: process.env.E2E_BASE_URL });
  let caseId;
  try {
    expect(
      (
        await page.request.post(`${base}/ecosystem/selection/${fixture.fixture}`, {
          headers,
          data: {},
        })
      ).ok(),
    ).toBeTruthy();
    const existing = (
      await (await page.request.get(`${base}/investigations`, { headers })).json()
    ).items.find((row) => row.title === 'Synthetic invoice arithmetic and recovery investigation');
    if (existing) {
      caseId = existing.id;
      await page.goto(`/investigations/${caseId}`);
    } else {
      await page.goto('/intelligence/reconciliation');
      await page.getByRole('button', { name: 'Publish reconciliation exceptions' }).click();
      await page.locator('summary').filter({ hasText: 'invoice_net: L5-INV' }).click();
      await page.getByRole('link', { name: 'Prepare investigation referral' }).click();
      await page
        .getByLabel('Case title', { exact: true })
        .fill('Synthetic invoice arithmetic and recovery investigation');
      await page
        .getByLabel('Reporting authority', { exact: true })
        .fill('Synthetic financial audit office');
      await page.getByLabel('Department ID', { exact: true }).fill('L5-DEPT');
      await page
        .getByLabel('Description and preliminary reason')
        .fill(
          'Verify the deliberately constructed 500-paise invoice arithmetic discrepancy in this isolated workflow fixture.',
        );
      const pending = page.waitForResponse(
        (r) => r.url().endsWith('/api/v1/investigations') && r.request().method() === 'POST',
      );
      await page.getByRole('button', { name: 'Create evidence-led case' }).click();
      const created = await pending;
      expect(created.status(), await created.text()).toBe(201);
      caseId = (await created.json()).id;
      await expect(page).toHaveURL(new RegExp(`/investigations/${caseId}$`));
    }
    await advance(page, headers, caseId, 'preliminary_review');
    await advance(page, headers, caseId, 'case_opened');
    const assigned = await (
      await page.request.get(`${base}/investigations/${caseId}`, { headers })
    ).json();
    if (!assigned.investigator_id)
      await action(page, 'Overview', 'assign', {
        'Assigned investigator': fixture.investigator_id,
        'Supervising officer': fixture.supervisor_id,
      });
    const investigator = await investigatorContext.newPage();
    investigator.setDefaultTimeout(15000);
    const investigatorHeaders = await login(
      investigator,
      accounts.investigator.email,
      accounts.investigator.password,
    );
    await investigator.goto(`/investigations/${caseId}`);
    for (const status of ['investigator_assigned', 'evidence_collection', 'financial_analysis'])
      await advance(investigator, investigatorHeaders, caseId, status);
    let tasks = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/tasks`, {
        headers: investigatorHeaders,
      })
    ).json();
    if (!tasks.items.length)
      await action(investigator, 'Assigned tasks', 'task', {
        'Task title': 'Check supplied invoice arithmetic',
        'Task assignee': fixture.investigator_id,
        'Due date': '2026-12-31',
      });
    tasks = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/tasks`, {
        headers: investigatorHeaders,
      })
    ).json();
    if (tasks.items[0].status !== 'completed')
      await action(investigator, 'Assigned tasks', 'task_status', {
        'Existing record ID': tasks.items[0].id,
        'Task status': 'completed',
      });
    await investigator
      .getByRole('button', { name: 'Contractor intelligence', exact: true })
      .click();
    await investigator.getByRole('link', { name: 'contractors: L5-CON', exact: true }).click();
    await expect(
      investigator.getByRole('heading', { name: 'Synthetic Level 5 Workflow Contractor' }),
    ).toBeVisible();
    await investigator.getByRole('button', { name: 'Projects', exact: true }).click();
    await investigator
      .getByRole('link', { name: 'Synthetic Level 5 Workflow Project', exact: true })
      .click();
    await investigator.getByRole('button', { name: 'Invoices', exact: true }).click();
    await investigator.getByRole('link', { name: 'L5-INV', exact: true }).first().click();
    await expect(investigator.getByRole('heading', { name: 'L5-INV', exact: true })).toBeVisible();
    await investigator.goto('/intelligence/document-chain/L5-TX');
    await expect(
      investigator.getByRole('heading', { name: 'Financial evidence chain' }),
    ).toBeVisible();
    await investigator.goto(`/investigations/${caseId}`);
    await investigator.getByRole('button', { name: 'Relationship graph', exact: true }).click();
    await investigator.getByRole('button', { name: 'Expand stored relationships' }).click();
    await expect(
      investigator.getByRole('table', { name: 'Case relationship supporting records' }),
    ).toBeVisible();
    await investigator
      .getByRole('table', { name: 'Case relationship supporting records' })
      .getByRole('link', { name: 'contracts: L5-CTR' })
      .first()
      .click();
    await expect(investigator.getByRole('heading', { name: 'L5-CTR', exact: true })).toBeVisible();
    await investigator.goto(`/investigations/${caseId}`);
    let evidence = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/evidence`, {
        headers: investigatorHeaders,
      })
    ).json();
    if (
      !evidence.items.some(
        (item) => item.source.kind === 'contracts' && item.source.id === 'L5-CTR',
      )
    )
      await action(investigator, 'Relationship graph', 'evidence', {
        'Source type': 'contracts',
        'Source record ID': 'L5-CTR',
      });
    evidence = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/evidence`, {
        headers: investigatorHeaders,
      })
    ).json();
    const invoiceEvidence = evidence.items.find((item) => item.source.kind === 'invoices').id;
    if (evidence.items.find((item) => item.id === invoiceEvidence).verification !== 'verified')
      await action(investigator, 'Documents and custody', 'evidence_event', {
        'Existing record ID': invoiceEvidence,
        'Custody event': 'verified',
      });
    const exposures = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/exposures`, {
        headers: investigatorHeaders,
      })
    ).json();
    if (!exposures.items.length)
      await action(investigator, 'Financial evidence', 'exposure', {
        'Financial measure': 'estimated',
        'Amount in integer paise (₹1 = 100 paise)': '500',
        'Shared financial source key (use the same key across related cases)': 'invoices:L5-INV',
        'Supporting evidence IDs, comma-separated': invoiceEvidence,
      });
    let responses = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/responses`, {
        headers: investigatorHeaders,
      })
    ).json();
    if (!responses.items.length)
      await action(investigator, 'Simulated responses', 'response_request', {
        'Due date': '2026-12-31',
      });
    await advance(investigator, investigatorHeaders, caseId, 'response_requested');
    responses = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/responses`, {
        headers: investigatorHeaders,
      })
    ).json();
    const requestId = responses.items[0].id;
    if (!responses.items[0].response)
      await action(investigator, 'Simulated responses', 'response', {
        'Existing record ID': requestId,
        'Supporting evidence IDs, comma-separated': invoiceEvidence,
      });
    if (responses.items[0].status !== 'sufficient')
      await action(investigator, 'Simulated responses', 'response_review', {
        'Existing record ID': requestId,
        'Response assessment': 'sufficient',
      });
    await advance(investigator, investigatorHeaders, caseId, 'response_received');
    let findings = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/findings`, {
        headers: investigatorHeaders,
      })
    ).json();
    if (!findings.items.length)
      await action(investigator, 'Findings', 'finding', {
        'Finding outcome': 'accounting_inconsistency',
        'Applicable policy or financial rule': 'Gross less deductions must equal invoice net.',
        'Evidence limitations':
          'Deliberately constructed isolated synthetic workflow fixture; no national or real-world conclusion.',
        'Supporting evidence IDs, comma-separated': invoiceEvidence,
        'Amount in integer paise (₹1 = 100 paise)': '500',
        'Canonical financial source key, kind:ID (required for financial impact)':
          'invoices:L5-INV',
      });
    for (const status of ['findings_drafted', 'supervisory_review'])
      await advance(investigator, investigatorHeaders, caseId, status);
    findings = await (
      await investigator.request.get(`${base}/investigations/${caseId}/parts/findings`, {
        headers: investigatorHeaders,
      })
    ).json();
    await page.goto(`/investigations/${caseId}`);
    if (findings.items[0].review?.status !== 'approved')
      await action(page, 'Supervisory review', 'finding_review', {
        'Existing record ID': findings.items[0].id,
        'Supervisory assessment': 'approved',
      });
    await advance(page, headers, caseId, 'decision_recorded');
    let recoveries = await (
      await page.request.get(`${base}/investigations/${caseId}/parts/recoveries`, {
        headers: headers,
      })
    ).json();
    if (!recoveries.items.length)
      await action(page, 'Financial recovery', 'recovery', {
        'Approved finding ID': findings.items[0].id,
        'Amount in integer paise (₹1 = 100 paise)': '500',
        'Due date': '2026-12-31',
      });
    recoveries = await (
      await page.request.get(`${base}/investigations/${caseId}/parts/recoveries`, { headers })
    ).json();
    if (!recoveries.items[0].settlements.some((entry) => entry.transaction_id === 'L5-REC'))
      await action(page, 'Financial recovery', 'settlement', {
        'Existing record ID': recoveries.items[0].id,
        'Source type': 'transactions',
        'Source record ID': 'L5-REC',
      });
    const detail = await (
      await page.request.get(`${base}/investigations/${caseId}`, { headers })
    ).json();
    expect(detail.financials.recovered_paise).toBe(500);
    expect(detail.financials.outstanding_recovery_paise).toBe(0);
    await advance(page, headers, caseId, 'closed');
    const download = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Report / save PDF' }).click();
    const file = await download;
    await file.saveAs('../.local/level5-case-report.html');
    const html = await readFile('../.local/level5-case-report.html', 'utf8');
    expect(html).toContain('NOT AN OFFICIAL GOVERNMENT INVESTIGATION');
    expect(html).toContain('L5-INV');
    const printPage = await investigatorContext.newPage();
    await printPage.setContent(html);
    await printPage.pdf({
      path: '../.local/level5-case-report.pdf',
      format: 'A4',
      printBackground: true,
    });
    await printPage.close();
    const reader = await readerContext.newPage();
    const readerHeaders = await login(reader, accounts.reader.email, accounts.reader.password);
    await reader.goto(`/investigations/${caseId}`);
    await expect(
      reader.getByText('Your current specialty has read access to this section.'),
    ).toBeVisible();
    expect(
      (
        await reader.request.post(`${base}/investigations/${caseId}/commands`, {
          headers: readerHeaders,
          data: {
            expected_revision: detail.revision,
            action: 'note',
            reason: 'This unauthorized write must fail.',
          },
        })
      ).status(),
    ).toBe(403);
    await page.getByRole('button', { name: 'Historical timeline', exact: true }).click();
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: '../.local/level5-case-timeline.png', fullPage: true });
    await writeFile(
      '../.local/level5-browser-results.json',
      JSON.stringify(
        {
          case_id: caseId,
          dataset: fixture.fixture,
          recovered_paise: 500,
          outstanding_paise: 0,
          workflows: ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I'],
          model_promotion: 'not attempted; safeguarded',
        },
        null,
        2,
      ),
    );
  } finally {
    await page.request.post(`${base}/ecosystem/selection/${original}`, { headers, data: {} });
    await investigatorContext.close();
    await readerContext.close();
  }
  await page.goto('/forensics/lab');
  await expect(page.getByRole('button', { name: 'Run locked research experiment' })).toBeDisabled();
  const models = await (await page.request.get(base + '/forensics/models', { headers })).json();
  expect(
    (
      await page.request.post(`${base}/forensics/models/${models.items[0].id}/activate`, {
        headers,
        data: {},
      })
    ).status(),
  ).toBe(409);
  const alerts = await (await page.request.get(base + '/forensics/alerts', { headers })).json();
  expect(alerts.items.length).toBeGreaterThan(0);
  await page.goto(`/forensics/alerts/${alerts.items[0].id}`);
  await expect(page.getByRole('table', { name: 'Supporting feature observations' })).toBeVisible();
  await page.getByLabel('Outcome').selectOption('under_review');
  await page
    .getByLabel('Evidence and reason')
    .fill(
      'Restricted research review only: inspect source evidence; no validated violation is established by this score.',
    );
  await page.getByRole('button', { name: 'Record validation revision' }).click();
  await expect(page.getByText(/Revision \d+: under_review/).last()).toBeVisible();
  const results = JSON.parse(await readFile('../.local/level5-browser-results.json', 'utf8'));
  results.workflows.push('J');
  results.model_promotion = 'blocked; real research alert reviewed separately';
  await writeFile('../.local/level5-browser-results.json', JSON.stringify(results, null, 2));
});

test('custody access and compact mobile investigation view', async ({ page }) => {
  const fixture = JSON.parse(await readFile('../.local/level5-browser-fixture.json', 'utf8'));
  const result = JSON.parse(await readFile('../.local/level5-browser-results.json', 'utf8'));
  const headers = await login(page, process.env.E2E_EMAIL, process.env.E2E_PASSWORD);
  const original = '39030076-9e22-4f97-9d16-ff4b0f186be1';
  try {
    expect(
      (
        await page.request.post(`${base}/ecosystem/selection/${fixture.fixture}`, {
          headers,
          data: {},
        })
      ).ok(),
    ).toBeTruthy();
    await page.goto(`/investigations/${result.case_id}`);
    await page.getByRole('button', { name: 'Documents and custody', exact: true }).click();
    await page.getByRole('button', { name: 'Load custody journal' }).click();
    await expect(page.getByRole('table', { name: 'Evidence custody journal' })).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole('button', { name: 'Overview', exact: true }).click();
    await expect(
      page.getByRole('heading', {
        name: 'Synthetic invoice arithmetic and recovery investigation',
      }),
    ).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBeTruthy();
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: '../.local/level5-case-mobile.png', fullPage: true });
  } finally {
    await page.request.post(`${base}/ecosystem/selection/${original}`, { headers, data: {} });
  }
});
