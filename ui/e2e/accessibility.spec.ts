// Accessibility: every page is scanned with axe-core against WCAG 2.2 level A and AA
// (contrast, labels, names, headings, ARIA), in the light and the dark theme.
// Automatic checks find part of the problems; see docs/design.md, "Accessibility".
import AxeBuilder from '@axe-core/playwright';
import { test, expect, type Page } from '@playwright/test';
import { createUser, deleteUser, importSampleEntries, signInByApi, type TestUser } from './helpers';

const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const THEMES = ['light', 'dark'] as const;

let user: TestUser;

test.beforeAll(async ({ request }) => {
  user = createUser('a11y');
  await signInByApi(request, user);
  expect(await importSampleEntries(request)).toBe(108);
});

test.afterAll(async ({ request }) => {
  await deleteUser(request, user);
});

/** Switch the theme the way the app does (the `dark` class on <html>), then let it settle. */
async function useTheme(page: Page, theme: (typeof THEMES)[number]): Promise<void> {
  await page.evaluate(
    (dark) => document.documentElement.classList.toggle('dark', dark),
    theme === 'dark',
  );
  await page.waitForTimeout(300); // colour transitions
}

/** Scan the page; on failure, list each rule with the elements that break it. */
async function expectNoViolations(page: Page): Promise<void> {
  // Cards fade in: scan once they are fully drawn, or half-faded text would fail contrast
  await page.waitForFunction(() =>
    document.getAnimations().every((animation) => animation.playState !== 'running'),
  );
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  const report = violations.map(
    (v) =>
      `${v.id} (${v.impact}): ${v.help}\n  ${v.nodes.map((n) => n.target.join(' ')).join('\n  ')}`,
  );
  expect(report, report.join('\n')).toEqual([]);
}

for (const theme of THEMES) {
  test(`sign-in page is accessible (${theme})`, async ({ page }) => {
    await page.goto('/login');
    await page.waitForLoadState('networkidle');
    await useTheme(page, theme);
    await expectNoViolations(page);
  });

  for (const path of ['/dashboard', '/stats', '/log', '/account', '/privacy']) {
    test(`${path} is accessible (${theme})`, async ({ page }) => {
      await signInByApi(page.request, user);
      await page.goto(path);
      await page.waitForLoadState('networkidle');
      await useTheme(page, theme);
      await expectNoViolations(page);
    });
  }
}

test('the Log dialog and the Undo message are accessible', async ({ page }) => {
  await signInByApi(page.request, user);
  await page.goto('/log');
  await page.waitForLoadState('networkidle');
  await page
    .getByRole('button', { name: /^Edit fill-up of/ })
    .first()
    .click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await expectNoViolations(page);

  await page.getByRole('button', { name: 'Cancel' }).click();
  for (const theme of THEMES) {
    await useTheme(page, theme);
    await page
      .getByRole('button', { name: /^Delete fill-up of/ })
      .first()
      .click();
    const undo = page.getByRole('status').getByRole('button', { name: 'Undo' });
    await expect(undo).toBeVisible();
    await page.waitForTimeout(300); // the message slides in
    await expectNoViolations(page);
    await undo.click();
    await expect(page.getByRole('status')).toContainText('restored');
  }
});
