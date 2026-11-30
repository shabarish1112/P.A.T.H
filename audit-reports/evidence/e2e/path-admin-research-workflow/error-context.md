# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: path.spec.js >> admin research workflow
- Location: frontend\e2e\path.spec.js:15:1

# Error details

```
Error: locator.click: Error: strict mode violation: getByRole('link', { name: /Datasets/ }) resolved to 2 elements:
    1) <a title="Datasets" href="/datasets" class="nav-item " data-discover="true" aria-label="Datasets">…</a> aka getByRole('link', { name: 'Datasets', description: 'Datasets' })
    2) <a href="/datasets" class="page-link " data-discover="true">Datasets</a> aka getByText('Datasets')

Call log:
  - waiting for getByRole('link', { name: /Datasets/ })

```

# Page snapshot

```yaml
- generic [ref=e3]:
  - complementary "Primary navigation" [ref=e4]:
    - navigation [ref=e5]:
      - link "Overview" [ref=e6] [cursor=pointer]:
        - /url: /
      - link "Datasets" [ref=e10] [cursor=pointer]:
        - /url: /datasets
      - link "Transactions" [ref=e14] [cursor=pointer]:
        - /url: /transactions
      - link "Profiles" [ref=e18] [cursor=pointer]:
        - /url: /profiles/vendors
      - link "ML Control" [ref=e22] [cursor=pointer]:
        - /url: /control
      - link "Anomaly Explorer" [ref=e26] [cursor=pointer]:
        - /url: /anomalies
      - link "Investigation" [ref=e30] [cursor=pointer]:
        - /url: /investigation
      - link "Visual Analytics" [ref=e34] [cursor=pointer]:
        - /url: /analytics
      - link "Review history" [ref=e38] [cursor=pointer]:
        - /url: /queue
      - link "Access & Audit" [ref=e42] [cursor=pointer]:
        - /url: /admin
  - generic [ref=e46]:
    - banner [ref=e47]:
      - button "P P.A.T.H." [ref=e48] [cursor=pointer]:
        - generic [ref=e49]: P
        - generic [ref=e50]: P.A.T.H.
      - navigation "Page navigation" [ref=e52]:
        - link "Overview" [ref=e53] [cursor=pointer]:
          - /url: /
        - link "Datasets" [ref=e54] [cursor=pointer]:
          - /url: /datasets
        - link "Transactions" [ref=e55] [cursor=pointer]:
          - /url: /transactions
        - link "Profiles" [ref=e56] [cursor=pointer]:
          - /url: /profiles/vendors
        - link "ML Control" [ref=e57] [cursor=pointer]:
          - /url: /control
        - link "Anomaly Explorer" [ref=e58] [cursor=pointer]:
          - /url: /anomalies
        - link "Investigation" [ref=e59] [cursor=pointer]:
          - /url: /investigation
        - link "Visual Analytics" [ref=e60] [cursor=pointer]:
          - /url: /analytics
        - link "Review history" [ref=e61] [cursor=pointer]:
          - /url: /queue
        - link "Access & Audit" [ref=e62] [cursor=pointer]:
          - /url: /admin
      - generic [ref=e63]:
        - generic [ref=e67]:
          - strong [ref=e68]: audit-admin@example.com
          - generic [ref=e69]: admin
        - button "Logout" [ref=e70] [cursor=pointer]
    - main [ref=e71]:
      - group [ref=e72]:
        - 'generic "About P.A.T.H.: find unusual patterns in public fund disbursals" [ref=e73] [cursor=pointer]'
      - generic [ref=e75]:
        - paragraph [ref=e76]: Workspace overview
        - heading "Executive Dashboard" [level=1] [ref=e77]
        - paragraph [ref=e78]: Operational screening overview for the active dataset and model run.
      - generic [ref=e79]:
        - article [ref=e80]:
          - generic [ref=e81]: Total disbursed
          - strong [ref=e82]: ₹45,63,40,382
          - generic [ref=e83]: No comparison run
        - article [ref=e84]:
          - generic [ref=e85]: Transactions
          - strong [ref=e86]: 1,000
          - generic [ref=e87]: No comparison run
        - article [ref=e88]:
          - generic [ref=e89]: Active anomalies
          - strong [ref=e90]: "50"
          - generic [ref=e91]: No comparison run
        - article [ref=e92]:
          - generic [ref=e93]: Flagged volume
          - strong [ref=e94]: ₹7,67,66,548
          - generic [ref=e95]: No comparison run
      - generic [ref=e96]:
        - generic [ref=e97]:
          - generic [ref=e98]:
            - generic [ref=e99]:
              - paragraph [ref=e100]: Signal trend
              - heading "Flagged activity" [level=2] [ref=e101]
            - generic [ref=e102]: Current Previous
          - img "Current and previous flagged transaction trend" [ref=e105]:
            - img [ref=e106]:
              - generic [ref=e107]: "0"
              - generic [ref=e109]: "3.5"
              - generic [ref=e111]: "7"
              - 'generic "2024-05: Current 3, Previous 0" [ref=e115]'
              - 'generic "2024-06: Current 1, Previous 0" [ref=e117]'
              - 'generic "2024-07: Current 1, Previous 0" [ref=e119]'
              - 'generic "2024-09: Current 1, Previous 0" [ref=e121]'
              - 'generic "2024-11: Current 3, Previous 0" [ref=e123]'
              - 'generic "2024-12: Current 2, Previous 0" [ref=e125]'
              - 'generic "2025-01: Current 2, Previous 0" [ref=e127]'
              - 'generic "2025-02: Current 1, Previous 0" [ref=e129]'
              - 'generic "2025-03: Current 6, Previous 0" [ref=e131]'
              - 'generic "2025-04: Current 1, Previous 0" [ref=e133]'
              - 'generic "2025-05: Current 2, Previous 0" [ref=e135]'
              - 'generic "2025-06: Current 2, Previous 0" [ref=e137]'
              - 'generic "2025-07: Current 1, Previous 0" [ref=e139]'
              - 'generic "2025-09: Current 2, Previous 0" [ref=e141]'
              - 'generic "2025-10: Current 2, Previous 0" [ref=e143]'
              - 'generic "2025-11: Current 3, Previous 0" [ref=e145]'
              - 'generic "2025-12: Current 2, Previous 0" [ref=e147]'
              - 'generic "2026-01: Current 5, Previous 0" [ref=e149]'
              - 'generic "2026-02: Current 3, Previous 0" [ref=e151]'
              - 'generic "2026-03: Current 7, Previous 0" [ref=e153]'
            - generic [ref=e154]:
              - generic [ref=e155]: 2024-05
              - generic [ref=e156]: 2024-06
              - generic [ref=e157]: 2024-07
              - generic [ref=e158]: 2024-09
              - generic [ref=e159]: 2024-11
              - generic [ref=e160]: 2024-12
              - generic [ref=e161]: 2025-01
              - generic [ref=e162]: 2025-02
              - generic [ref=e163]: 2025-03
              - generic [ref=e164]: 2025-04
              - generic [ref=e165]: 2025-05
              - generic [ref=e166]: 2025-06
              - generic [ref=e167]: 2025-07
              - generic [ref=e168]: 2025-09
              - generic [ref=e169]: 2025-10
              - generic [ref=e170]: 2025-11
              - generic [ref=e171]: 2025-12
              - generic [ref=e172]: 2026-01
              - generic [ref=e173]: 2026-02
              - generic [ref=e174]: 2026-03
        - generic [ref=e175]:
          - paragraph [ref=e176]: Review capacity
          - heading "50" [level=2] [ref=e177]
          - paragraph [ref=e178]: Top-K alerts available to reviewers in the active cycle.
          - generic [ref=e179]: Unusual ≠ Fraudulent
      - region [ref=e181]:
        - generic [ref=e182]:
          - heading "Analysis summary" [level=2] [ref=e183]
          - button "Refresh summary" [disabled] [ref=e184]
        - status [ref=e185]: Loading…
```

# Test source

```ts
  1  | import { expect, test } from '@playwright/test';
  2  | 
  3  | const email = process.env.E2E_EMAIL;
  4  | const password = process.env.E2E_PASSWORD;
  5  | 
  6  | test.beforeEach(async ({ page }) => {
  7  |   if (!email || !password) throw new Error('E2E_EMAIL and E2E_PASSWORD are required');
  8  |   await page.goto('/login');
  9  |   await page.getByLabel('Email').fill(email);
  10 |   await page.getByLabel('Password').fill(password);
  11 |   await page.getByRole('button', { name: 'Sign in' }).click();
  12 |   await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible();
  13 | });
  14 | 
  15 | test('admin research workflow', async ({ page }) => {
> 16 |   await page.getByRole('link', { name: /Datasets/ }).click();
     |                                                      ^ Error: locator.click: Error: strict mode violation: getByRole('link', { name: /Datasets/ }) resolved to 2 elements:
  17 |   await expect(page.getByRole('heading', { name: 'Dataset Management' })).toBeVisible();
  18 |   await page.getByLabel('CSV file').setInputFiles('../data/public_fund_demo.csv');
  19 |   await page.getByLabel(/Confirm replacement/).check();
  20 |   await page.getByRole('button', { name: 'Upload and validate' }).click();
  21 |   await expect(page.getByText(/accepted/)).toBeVisible({ timeout: 120_000 });
  22 | 
  23 |   await page.getByRole('link', { name: /ML Control/ }).click();
  24 |   await page.getByRole('button', { name: 'Run model' }).click();
  25 |   await expect(page.getByText('completed', { exact: true })).toBeVisible({ timeout: 120_000 });
  26 | 
  27 |   await page.getByRole('link', { name: /Anomaly Explorer/ }).click();
  28 |   const firstRow = page.locator('tbody tr').first();
  29 |   await expect(firstRow).toBeVisible();
  30 |   await firstRow.click();
  31 |   await expect(page.getByText('PATH Insight')).toBeVisible();
  32 |   await page.getByLabel('Status').selectOption('Escalated');
  33 |   await page.getByLabel('Review note').fill('E2E human validation action.');
  34 |   await page.getByRole('button', { name: 'Record decision' }).click();
  35 |   await expect(page.getByText(/recorded in the audit trail/)).toBeVisible();
  36 | 
  37 |   await page.getByRole('link', { name: /Access & Audit/ }).click();
  38 |   await expect(page.getByRole('heading', { name: 'Access & Audit' })).toBeVisible();
  39 |   await expect(page.getByText('review.update')).toBeVisible();
  40 |   await page.getByRole('button', { name: 'Logout' }).click();
  41 |   await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  42 | });
  43 | 
  44 | test('unauthorized route redirects to login', async ({ browser }) => {
  45 |   const context = await browser.newContext();
  46 |   const page = await context.newPage();
  47 |   await page.goto('/transactions');
  48 |   await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  49 |   await context.close();
  50 | });
  51 | 
```