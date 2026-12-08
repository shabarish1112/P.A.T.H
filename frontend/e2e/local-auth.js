import { expect } from '@playwright/test';

export async function signInLocal(page, email, password) {
  await expect
    .poll(
      async () => {
        try {
          return (
            await page.request.get('http://127.0.0.1:18000/health/ready', { timeout: 2000 })
          ).status();
        } catch {
          return 0;
        }
      },
      { timeout: 30000 },
    )
    .toBe(200);
  await page.goto('/login');
  try {
    await page.getByLabel('Email').fill(email);
    await page.getByLabel('Password', { exact: true }).fill(password);
    const pending = page.waitForResponse(
      (response) =>
        response.url().endsWith('/api/auth/login') && response.request().method() === 'POST',
    );
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    const response = await pending;
    expect(response.ok()).toBeTruthy();
    const token = (await response.json()).access_token;
    await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible({
      timeout: 30000,
    });
    return { Authorization: `Bearer ${token}` };
  } catch (error) {
    // Failed browser snapshots must not retain a real local fixture credential.
    const input = page.getByLabel('Password', { exact: true });
    if (await input.count()) await input.fill('', { timeout: 1000 }).catch(() => {});
    throw error;
  }
}
