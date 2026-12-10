// "Try the demo": the shared demo account and what it may not do.
// Needs the demo account, which the backend's daily jobs create on start.
import { readFileSync } from 'node:fs';
import { test, expect } from '@playwright/test';

test('Try the demo signs in to the shared demo account with sample data', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('button', { name: 'Try the demo' }).click();

  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.locator('.sidebar__user')).toHaveText('demo');
  await expect(page.locator('.sidebar__demo')).toHaveText('Shared demo');

  const entries = (await (await page.request.get('/api/entries/')).json()) as {
    entries: unknown[];
  };
  expect(entries.entries.length).toBeGreaterThan(100);
});

test('the demo has an electric car too, with charges in kWh', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('button', { name: 'Try the demo' }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  // The fuel car is shown first; the electric one is in the Car menu
  const picker = page.getByRole('complementary').getByRole('combobox', { name: 'Car' });
  await expect(picker.locator('option:checked')).toHaveText('My car');
  await picker.selectOption({ label: 'Electric car' });
  await expect(page.getByRole('heading', { name: 'Recent charges' })).toBeVisible();
  // Regression: the electric car's pages said "Spent on fuel"
  await expect(page.getByText('Spent on charging')).toBeVisible();
  await expect(page.getByText(/fuel/i)).toHaveCount(0);

  await page.getByRole('complementary').getByRole('link', { name: 'Log' }).click();
  const form = page.getByRole('form', { name: 'New charge' });
  await expect(form.getByLabel('kWh', { exact: true })).toBeVisible();
  await expect(page.getByRole('columnheader', { name: 'Price/kWh' })).toBeVisible();
  await expect(page.getByRole('row').nth(1)).toContainText('kWh/100 km');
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

test('the demo shows the Scan button but says scanning is off', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('button', { name: 'Try the demo' }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.goto('/log');

  await page.getByRole('button', { name: 'Scan photos' }).click();

  await expect(page.getByText('Scanning is turned off in the demo.')).toBeVisible();
  await expect(page.getByRole('dialog', { name: 'Scan a fill-up' })).toBeHidden();
});
