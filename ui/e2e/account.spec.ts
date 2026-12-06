// The Account page: data download, email and password change, deleting data.
// The tests run in order on one account, as a user would.
import { readFileSync } from 'node:fs';
import { test, expect, type Page } from '@playwright/test';
import {
  createUser,
  deleteUser,
  importSampleEntries,
  signInByApi,
  signInByForm,
  type TestUser,
} from './helpers';

test.describe.configure({ mode: 'serial' });

let user: TestUser;
let other: TestUser;

test.beforeAll(() => {
  user = createUser('account');
  other = createUser('other');
});

test.afterAll(async ({ request }) => {
  await deleteUser(request, user);
  await deleteUser(request, other);
});

async function openAccount(page: Page): Promise<void> {
  await signInByApi(page.request, user);
  await page.goto('/account');
  await expect(page.getByRole('heading', { name: /Account/ })).toBeVisible();
}

test('Download my data returns the account and all its entries as JSON', async ({ page }) => {
  await signInByApi(page.request, user);
  expect(await importSampleEntries(page.request)).toBe(108);
  await openAccount(page);

  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: 'Download my data' }).click(),
  ]);

  expect(download.suggestedFilename()).toMatch(/^tankiq-export-e2e-account-.+\.json$/);
  const data = JSON.parse(readFileSync(await download.path(), 'utf8')) as {
    account: { username: string };
    entries: unknown[];
  };
  expect(data.account.username).toBe(user.username);
  expect(data.entries).toHaveLength(108);
});

test('changing the email refuses an address in use, then accepts a new one', async ({ page }) => {
  await openAccount(page);
  await page.getByRole('button', { name: 'Change email' }).click();

  await page.getByLabel('New email').fill(other.email);
  await page.locator('.account__confirm').getByLabel('Password').fill(user.password);
  await page.getByRole('button', { name: 'Save email' }).click();
  await expect(page.getByRole('alert')).toHaveText('This email address is already in use.');

  const newEmail = `new-${user.email}`;
  await page.getByLabel('New email').fill(newEmail);
  await page.locator('.account__confirm').getByLabel('Password').fill(user.password);
  await page.getByRole('button', { name: 'Save email' }).click();

  await expect(page.locator('.account__details')).toContainText(newEmail);
  user.email = newEmail;
});

test('changing the password signs out other browsers but not this one', async ({
  page,
  browser,
}) => {
  const otherBrowser = await browser.newContext();
  const otherPage = await otherBrowser.newPage();
  await signInByApi(otherPage.request, user);
  await otherPage.goto('/dashboard');
  await expect(otherPage).toHaveURL(/\/dashboard$/);

  await openAccount(page);
  const form = page.locator('form[aria-labelledby=password-title]');
  const newPassword = `${user.password} changed`;
  await form.getByLabel('Current password').fill('not the password');
  await form.getByLabel('New password', { exact: true }).fill(newPassword);
  await form.getByLabel('Repeat new password').fill(newPassword);
  await form.getByRole('button', { name: 'Change password' }).click();
  await expect(page.getByRole('alert')).toHaveText('The current password is incorrect.');

  await form.getByLabel('Current password').fill(user.password);
  await form.getByLabel('New password', { exact: true }).fill(newPassword);
  await form.getByLabel('Repeat new password').fill(newPassword);
  await form.getByRole('button', { name: 'Change password' }).click();
  await expect(page.locator('.feedback--success')).toContainText('Password changed');
  user.password = newPassword;

  await otherPage.goto('/dashboard');
  await expect(otherPage).toHaveURL(/\/login/);
  await page.reload();
  await expect(page).toHaveURL(/\/account$/);
  await otherBrowser.close();
});

test('deleting all entries asks for the password', async ({ page }) => {
  await openAccount(page);
  const dangerZone = page.locator('.account__card--danger');
  await dangerZone.getByRole('button', { name: 'Delete all entries' }).click();

  await dangerZone.getByLabel('Password').fill('not the password');
  await dangerZone.locator('form').getByRole('button', { name: 'Delete all entries' }).click();
  await expect(page.getByRole('alert')).toHaveText('The password is incorrect.');

  await dangerZone.getByLabel('Password').fill(user.password);
  await dangerZone.locator('form').getByRole('button', { name: 'Delete all entries' }).click();
  await expect(page.locator('.feedback--success')).toContainText('All entries were deleted');

  const entries = (await (await page.request.get('/api/entries/')).json()) as {
    entries: unknown[];
  };
  expect(entries.entries).toHaveLength(0);
});

test('deleting the account signs out, and the account can no longer sign in', async ({
  page,
}) => {
  await openAccount(page);
  const dangerZone = page.locator('.account__card--danger');
  await dangerZone.getByRole('button', { name: 'Delete account' }).click();
  await dangerZone.getByLabel('Password').fill(user.password);
  await dangerZone.getByRole('button', { name: 'Delete my account' }).click();

  await expect(page).toHaveURL(/\/login/);
  await signInByForm(page, user.username, user.password);
  await expect(page.getByRole('alert')).toHaveText('Invalid username or password.');
});
