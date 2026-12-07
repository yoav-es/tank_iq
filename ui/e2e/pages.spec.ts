// The main pages with data: Log, Statistics, layout and preferences.
// Several tests guard against bugs that were found and fixed (marked "Regression").
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { test, expect } from '@playwright/test';
import {
  REPO_ROOT,
  createUser,
  deleteUser,
  importSampleEntries,
  signInByApi,
  type TestUser,
} from './helpers';

let user: TestUser;

test.beforeAll(async ({ request }) => {
  user = createUser('pages');
  await signInByApi(request, user);
  expect(await importSampleEntries(request)).toBe(108);
});

test.afterAll(async ({ request }) => {
  await deleteUser(request, user);
});

test.beforeEach(async ({ page }) => {
  await signInByApi(page.request, user);
});

test('Log: add, edit and delete an entry', async ({ page }) => {
  await page.goto('/log');
  const form = page.locator('form.log__add-form');
  await form.getByLabel('Date', { exact: true }).fill('2025-12-01');
  await form.getByLabel('Distance (km)').fill('612.5');
  await form.getByLabel('Liters').fill('41.2');
  await form.getByLabel('Price per Liter').fill('7.05');
  await form.getByLabel('Notes').fill('e2e fill-up');
  await form.getByRole('button', { name: 'Add Entry' }).click();

  const row = page.getByRole('row', { name: /e2e fill-up/ });
  await expect(row).toContainText('01/12/2025');
  await expect(row).toContainText('612.5');

  await row.getByRole('button', { name: 'Edit' }).click();
  const editing = page.getByRole('row').filter({ has: page.getByRole('button', { name: 'Save' }) });
  await editing.getByLabel('Notes').fill('e2e fill-up, edited');
  await editing.getByRole('button', { name: 'Save' }).click();
  const edited = page.getByRole('row', { name: /e2e fill-up, edited/ });
  await expect(edited).toBeVisible();

  await edited.getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByRole('row', { name: /e2e fill-up/ })).toHaveCount(0);
});

test('Regression: Statistics shows its report when opened directly and after a refresh', async ({
  page,
}) => {
  await page.goto('/stats');
  await expect(page.getByRole('heading', { name: 'General Summary' })).toBeVisible();
  await expect(page.locator('.report__block canvas').first()).toBeVisible();

  await page.reload();
  await expect(page.getByRole('heading', { name: 'General Summary' })).toBeVisible();
});

test('Statistics summary is written for one driver, with full month names', async ({ page }) => {
  await page.goto('/stats');
  const summary = page.locator('.report__block').first();
  await expect(summary).toContainText('In 2025 you drove 15,347 km');
  await expect(summary).toContainText('than in an average year');

  await page.getByRole('button', { name: 'Monthly' }).click();
  await expect(summary).toContainText('In November 2025 you drove');
  await expect(summary).not.toContainText('fleet');
});

test('Regression: every sidebar icon keeps its size next to its label', async ({ page }) => {
  await page.goto('/dashboard');
  const icons = page.locator('.sidebar__icon');
  await expect(icons).toHaveCount(4);
  for (const icon of await icons.all()) {
    const box = await icon.boundingBox();
    expect(box?.width).toBe(18);
    expect(box?.height).toBe(18);
  }
});

test('Dashboard numbers are formatted for reading', async ({ page }) => {
  await page.goto('/dashboard');
  const tiles = page.locator('.dashboard__stat-card');
  await expect(tiles.filter({ hasText: 'Total Distance' })).toContainText(/\d{1,3}(,\d{3})+ km/);
  await expect(tiles.filter({ hasText: 'Total Cost' })).toContainText(/₪\d{1,3}(,\d{3})+$/);
  await expect(tiles.filter({ hasText: 'Avg Cost/L' })).toContainText(/₪\d+\.\d{2}\/L/);
});

test('pages load nothing from other websites (fonts and icons are bundled)', async ({
  page,
  baseURL,
}) => {
  const ownOrigin = new URL(baseURL!).origin;
  const outside: string[] = [];
  page.on('request', (request) => {
    const url = request.url();
    if (url.startsWith('http') && new URL(url).origin !== ownOrigin) outside.push(url);
  });
  for (const url of ['/dashboard', '/stats', '/log', '/account']) {
    await page.goto(url);
    await page.waitForLoadState('networkidle');
  }
  expect(outside).toEqual([]);
});

test('the Monthly / Yearly switch tells screen readers which view is on', async ({ page }) => {
  await page.goto('/dashboard');
  const period = page.getByRole('group', { name: 'Period' });
  const monthly = period.getByRole('button', { name: 'Monthly' });
  const yearly = period.getByRole('button', { name: 'Yearly' });
  await expect(monthly).toHaveAttribute('aria-pressed', 'true');
  await expect(yearly).toHaveAttribute('aria-pressed', 'false');

  await yearly.click();
  await expect(yearly).toHaveAttribute('aria-pressed', 'true');
  await expect(monthly).toHaveAttribute('aria-pressed', 'false');
});

test('Layout on a phone: the menu is at the bottom, the theme button and sign out at the top', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/log');
  await expect(page.locator('.sidebar')).toBeHidden();

  // The menu bar sits at the bottom of the screen and leads to each page
  const menu = page.locator('nav.tabbar');
  await expect(menu).toBeVisible();
  const box = await menu.boundingBox();
  expect(box!.y + box!.height).toBeCloseTo(844, 0);
  await menu.getByRole('link', { name: 'Statistics' }).click();
  await expect(page).toHaveURL(/\/stats$/);
  await expect(menu.getByRole('link', { name: 'Statistics' })).toHaveClass(/tabbar__link--active/);

  await expect(page.getByRole('button', { name: 'Switch to dark mode' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Privacy' })).toBeAttached();
});

test('the background wheel is hidden from screen readers', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page.locator('svg.wheel')).toHaveAttribute('aria-hidden', 'true');
});

test('dark mode stays on after a reload', async ({ page }) => {
  await page.goto('/dashboard');
  await page.getByRole('button', { name: 'Switch to dark mode' }).click();
  await expect(page.locator('html')).toHaveClass(/dark/);

  await page.reload();
  await expect(page.locator('html')).toHaveClass(/dark/);
  await page.getByRole('button', { name: 'Switch to light mode' }).click();
  await expect(page.locator('html')).not.toHaveClass(/dark/);
});

test('the sidebar shows the version from package.json', async ({ page }) => {
  const { version } = JSON.parse(
    readFileSync(path.join(REPO_ROOT, 'ui', 'package.json'), 'utf8'),
  ) as { version: string };
  await page.goto('/dashboard');
  await expect(page.locator('.sidebar')).toContainText(`Version ${version}`);
});

test('pages load without script errors', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  for (const url of ['/dashboard', '/stats', '/log', '/account', '/privacy']) {
    await page.goto(url);
    await page.waitForLoadState('networkidle');
  }
  expect(errors).toEqual([]);
});
