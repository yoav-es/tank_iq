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

test('Log: add, edit, delete and undo a fill-up', async ({ page }) => {
  await page.goto('/log');
  const form = page.getByRole('form', { name: 'New fill-up' });
  await form.getByLabel('Date').fill('2025-12-01');
  await form.getByLabel('Distance (km)').fill('612.5');
  await form.getByLabel('Liters').fill('41.2');
  await form.getByLabel('Price per liter (₪)').fill('7.05');
  await form.getByLabel('Notes (optional)').fill('e2e fill-up');
  await form.getByRole('button', { name: 'Add fill-up' }).click();
  await expect(page.getByRole('status')).toContainText('Fill-up added: 14.9 km/L');

  const row = page.getByRole('row', { name: /e2e fill-up/ });
  await expect(row).toContainText('1 Dec 2025');
  await expect(row).toContainText('612.5 km');
  // The form is empty again, dated today, for the next fill-up
  await expect(form.getByLabel('Distance (km)')).toHaveValue('');

  // Edit in a dialog
  await row.getByRole('button', { name: 'Edit fill-up of 1 Dec 2025' }).click();
  const dialog = page.getByRole('dialog', { name: 'Edit fill-up of 1 Dec 2025' });
  await expect(dialog.getByLabel('Distance (km)')).toHaveValue('612.5');
  await dialog.getByLabel('Notes (optional)').fill('e2e fill-up, edited');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toBeHidden();
  const edited = page.getByRole('row', { name: /e2e fill-up, edited/ });
  await expect(edited).toBeVisible();

  // Delete at once, without a question; Undo brings it back
  await edited.getByRole('button', { name: 'Delete fill-up of 1 Dec 2025' }).click();
  await expect(page.getByRole('row', { name: /e2e fill-up/ })).toHaveCount(0);
  await page.getByRole('status').getByRole('button', { name: 'Undo' }).click();
  await expect(page.getByRole('status')).toContainText('Fill-up of 1 Dec 2025 restored');
  const restored = page.getByRole('row', { name: /e2e fill-up, edited/ });
  await expect(restored).toContainText('612.5 km');

  await restored.getByRole('button', { name: 'Delete fill-up of 1 Dec 2025' }).click();
  await expect(page.getByRole('row', { name: /e2e fill-up/ })).toHaveCount(0);
});

test('Log: with odometer readings, the distance is worked out from the previous one', async ({
  page,
}) => {
  await page.goto('/log');
  const form = page.getByRole('form', { name: 'New fill-up' });
  const addFillUp = async (date: string, odometer: string, distance: string, notes: string) => {
    await form.getByLabel('Date').fill(date);
    await form.getByLabel('Odometer (km)').fill(odometer);
    await form.getByLabel('Distance (km)').fill(distance);
    await form.getByLabel('Liters').fill('40');
    await form.getByLabel('Price per liter (₪)').fill('7');
    await form.getByLabel('Notes (optional)').fill(notes);
    await form.getByRole('button', { name: 'Add fill-up' }).click();
  };

  // The first reading needs a distance: there is nothing before it to subtract
  await addFillUp('2025-12-10', '84000', '', 'e2e odometer first');
  await expect(page.getByRole('status')).toContainText('no earlier odometer reading');
  await form.getByLabel('Distance (km)').fill('500');
  await form.getByRole('button', { name: 'Add fill-up' }).click();
  await expect(page.getByRole('row', { name: /e2e odometer first/ })).toContainText('at 84,000 km');

  // The next one: distance left empty, worked out as 84,620 - 84,000
  await addFillUp('2025-12-20', '84620', '', 'e2e odometer second');
  const second = page.getByRole('row', { name: /e2e odometer second/ });
  await expect(second).toContainText(/\b620(\.0)? km/);
  await expect(second).toContainText('at 84,620 km');

  for (const notes of ['second', 'first']) {
    const row = page.getByRole('row', { name: new RegExp(`e2e odometer ${notes}`) });
    await row.getByRole('button', { name: /Delete fill-up/ }).click();
    await expect(row).toHaveCount(0);
  }
});

test('Log: efficiency better than the average is marked, in words too', async ({ page }) => {
  await page.goto('/log');
  await page.getByLabel('Sort by').selectOption({ label: 'Best efficiency' });
  const best = page.locator('tbody tr').first().locator('.tag');
  await expect(best).toHaveClass(/tag--good/);
  await expect(best).toContainText('better than your average');

  await page.getByLabel('Sort by').selectOption({ label: 'Worst efficiency' });
  await expect(page.locator('tbody tr').first().locator('.tag')).not.toHaveClass(/good/);
});

test('Log on a phone: cards instead of the table, and the form opens in a dialog', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/log');
  await expect(page.locator('table')).toBeHidden();
  await expect(page.locator('.entry-list__card')).toHaveCount(10);
  const cardWidth = (await page.locator('.entry-list__card').first().boundingBox())!.width;
  expect(cardWidth).toBeLessThan(390); // nothing wider than the screen

  await page.getByRole('button', { name: 'Add fill-up' }).click();
  const dialog = page.getByRole('dialog', { name: 'New fill-up' });
  await expect(dialog.getByLabel('Date')).toBeFocused();
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await expect(dialog).toBeHidden();
});

test('Regression: Statistics shows its report when opened directly and after a refresh', async ({
  page,
}) => {
  await page.goto('/stats');
  await expect(page.getByRole('heading', { name: '2025 at a glance' })).toBeVisible();
  await expect(page.locator('.stats__chart canvas').first()).toBeVisible();

  await page.reload();
  await expect(page.getByRole('heading', { name: '2025 at a glance' })).toBeVisible();
});

test('Statistics summary is written for one driver, with full month names', async ({ page }) => {
  await page.goto('/stats');
  const summary = page.getByRole('region', { name: '2025 at a glance' });
  await expect(summary).toContainText('In 2025 you drove 15,347 km');
  await expect(summary).toContainText('than in an average year');
  // Regression: the sentence and the insight below it agree ("slightly" = within 10%)
  await expect(summary).toContainText('efficiency was slightly higher');
  await expect(summary).toContainText('Fuel consumption was close to average.');
  await expect(summary.getByRole('definition').first()).toHaveText('15,347 km');

  await page.getByRole('button', { name: 'Monthly' }).click();
  const month = page.getByRole('region', { name: 'November 2025 at a glance' });
  await expect(month).toContainText('In November 2025 you drove');
  await expect(month).not.toContainText('fleet');
});

test('Statistics: periods are listed by name, and each chart is described in words', async ({
  page,
}) => {
  await page.goto('/stats');
  const year = page.getByLabel('Year');
  await expect(year.locator('option:checked')).toHaveText('2025');
  await year.selectOption('2024');
  await expect(page.getByRole('heading', { name: '2024 at a glance' })).toBeVisible();
  await expect(page.getByRole('img', { name: /^Efficiency by month, 2024\./ })).toHaveAttribute(
    'aria-label',
    /Highest .* km\/L \(\w{3}\), lowest .* Your average is/,
  );

  await page.getByRole('button', { name: 'Monthly' }).click();
  await expect(page.getByLabel('Month').locator('option:checked')).toHaveText('November 2025');
  await expect(
    page.getByRole('img', { name: /^Spent on fuel by fill-up\. \d+ fill-ups/ }),
  ).toBeVisible();
  await expect(
    page.getByRole('img', { name: /^How efficient your fill-ups were: most/ }),
  ).toBeVisible();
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
  const tile = (label: string) => page.locator('.dashboard__tile').filter({ hasText: label });
  await expect(tile('Distance driven')).toContainText(/78,974\s*km/);
  await expect(tile('Spent on fuel')).toContainText(/₪\d{1,3}(,\d{3})+/);
  await expect(tile('Average price')).toContainText(/₪\d+\.\d{2}\s*per L/);
});

test('Dashboard: the latest month on the key tile, compared with your average', async ({
  page,
}) => {
  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(
    /^Good (morning|afternoon|evening)$/,
  );
  await expect(page.getByText('108 fill-ups since November 2017')).toBeVisible();

  const hero = page.locator('.dashboard__hero');
  await expect(hero).toContainText('Average efficiency, November 2025');
  await expect(hero).toContainText(/km\/L (better|worse) than your average|Same as your average/);

  await page.getByRole('button', { name: 'Yearly' }).click();
  await expect(hero).toContainText('Average efficiency, 2025');
  await expect(hero).toContainText(/2024/);
  await expect(page.getByRole('heading', { name: 'Efficiency by year' })).toBeVisible();
});

test('Dashboard: the chart is described in words, and the three latest fill-ups are listed', async ({
  page,
}) => {
  await page.goto('/dashboard');
  const chart = page.getByRole('img', { name: /^Efficiency, last 12 months/ });
  await expect(chart).toHaveAttribute('aria-label', /Your average is \d+\.\d km\/L/);

  const recent = page.getByRole('region', { name: 'Recent fill-ups' }).getByRole('listitem');
  await expect(recent).toHaveCount(3);
  await expect(recent.first()).toContainText('14 Nov 2025');
  await page.getByRole('link', { name: 'View all' }).click();
  await expect(page).toHaveURL(/\/log$/);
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

test('Privacy: the contents list leads to each section, and the menu stays', async ({ page }) => {
  await page.goto('/privacy');
  const contents = page.getByRole('navigation', { name: 'On this page' });
  await expect(contents.getByRole('link')).toHaveCount(10);
  await contents.getByRole('link', { name: 'Your rights' }).click();
  await expect(page).toHaveURL(/\/privacy#your-rights$/);
  await expect(page.getByRole('heading', { name: 'Your rights' })).toBeInViewport();
  // Signed in, the privacy notice keeps the app's menu (since 2.4.0)
  await expect(page.getByRole('navigation', { name: 'Main' }).first()).toBeVisible();
});
