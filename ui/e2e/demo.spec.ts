// "Try the demo": the shared demo account and what it may not do.
// Needs the demo account, which the daily-jobs service creates on start.
import { readFileSync } from 'node:fs';
import { test, expect } from '@playwright/test';

test('Try the demo signs in to the shared demo account with sample data', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('button', { name: 'Try the demo' }).click();

  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.locator('.sidebar__user')).toHaveText('demo');
  await expect(page.locator('.sidebar__demo')).toHaveText('Demo, reset daily');

  const entries = (await (await page.request.get('/api/entries/')).json()) as {
    entries: unknown[];
  };
  expect(entries.entries.length).toBeGreaterThan(100);
});

test('the demo account cannot change its email or password, or delete anything', async ({
  page,
}) => {
  await page.goto('/login');
  await page.getByRole('button', { name: 'Try the demo' }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.getByRole('link', { name: 'Account' }).click();

  await expect(page.locator('.account__demo')).toContainText('shared demo account');
  await expect(page.getByRole('button', { name: 'Change email' })).toBeDisabled();
  await expect(page.getByLabel('Current password')).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Delete all entries' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Delete account' })).toBeDisabled();

  // Downloading the data is allowed
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: 'Download my data' }).click(),
  ]);
  const data = JSON.parse(readFileSync(await download.path(), 'utf8')) as { entries: unknown[] };
  expect(data.entries.length).toBeGreaterThan(100);
});
