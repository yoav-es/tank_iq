// Signing in and out, and what a signed-out visitor can reach.
import { test, expect } from '@playwright/test';
import { createUser, deleteUser, signInByForm, type TestUser } from './helpers';

let user: TestUser;

test.beforeAll(() => {
  user = createUser('auth');
});

test.afterAll(async ({ request }) => {
  await deleteUser(request, user);
});

test('a signed-out visitor is sent to sign-in, then on to the page they asked for', async ({
  page,
}) => {
  await page.goto('/stats');
  await expect(page).toHaveURL(/\/login\?redirect=(%2F|\/)stats$/);

  await signInByForm(page, user.username, user.password);

  await expect(page).toHaveURL(/\/stats$/);
  await expect(page.locator('.sidebar__user')).toHaveText(user.username);
});

test('a wrong password shows an error and clears the password field', async ({ page }) => {
  await page.goto('/login');
  await signInByForm(page, user.username, 'not the password');

  await expect(page.getByRole('alert')).toHaveText('Invalid username or password.');
  await expect(page.getByLabel('Password')).toHaveValue('');
});

test('signing in with the email address, in any case, works', async ({ page }) => {
  await page.goto('/login');
  await signInByForm(page, user.email.toUpperCase(), user.password);
  await expect(page).toHaveURL(/\/dashboard$/);
});

test('after signing out, the Back button does not show the account again', async ({ page }) => {
  await page.goto('/login');
  await signInByForm(page, user.username, user.password);
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.goto('/log');
  await expect(page.getByRole('button', { name: 'Add fill-up' })).toBeVisible();

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goBack();

  await expect(page).toHaveURL(/\/login/);
  await expect(page.locator('.sidebar__user')).toHaveCount(0);
});

test('when the session ends elsewhere, the next action leads to sign-in with a notice', async ({
  page,
  context,
}) => {
  await page.goto('/login');
  await signInByForm(page, user.username, user.password);
  await expect(page).toHaveURL(/\/dashboard$/);
  // Let the Dashboard finish loading: a request still running when the cookies go
  // would already lead to sign-in, before the click this test is about (seen in CI)
  await page.waitForLoadState('networkidle');

  await context.clearCookies(); // as if the session expired or was ended elsewhere
  await page.getByRole('link', { name: 'Log' }).click();

  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole('status')).toContainText('Your session has ended');
});

test('the privacy notice is public and linked from the sign-in page', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('link', { name: 'Privacy' }).click();

  await expect(page).toHaveURL(/\/privacy$/);
  await expect(page.getByRole('heading', { name: 'Privacy notice' })).toBeVisible();
  for (const fact of ['2 years', '7 days', 'tankiq_session', 'last part removed']) {
    await expect(page.locator('article')).toContainText(fact);
  }
});
