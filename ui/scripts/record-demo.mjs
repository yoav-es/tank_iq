// Records the README's demo GIF (docs/images/demo.gif) from the running app:
// "Try the demo", the Dashboard, adding a fill-up on the Log, back to the
// Dashboard, the electric car from the Car menu, dark mode. Run with the Docker stack up and the demo sign-in on:
//
//   npx playwright install ffmpeg   (first time only: Playwright records video with it)
//   node scripts/record-demo.mjs    (PW_CHANNEL=msedge to use Edge instead of Playwright's Chromium)
//
// Playwright records a video; ffmpeg (in a throwaway Alpine container, so
// nothing is installed) turns it into a GIF with a palette made for it. The
// fill-up added on the way is deleted again, so the demo data is unchanged.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, renameSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';

const BASE_URL = process.env.E2E_BASE_URL ?? 'http://localhost';
const SIZE = { width: 1280, height: 800 };
const NOTE = 'Weekend trip to the north';
const OUTPUT = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../docs/images/demo.gif',
);

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const work = mkdtempSync(path.join(tmpdir(), 'tankiq-demo-'));

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined });
const context = await browser.newContext({
  baseURL: BASE_URL,
  viewport: SIZE,
  recordVideo: { dir: work, size: SIZE },
});
const page = await context.newPage();
const menu = page.getByRole('navigation', { name: 'Main' }).first();

try {
  await page.goto('/login');
  await page.getByRole('button', { name: 'Try the demo' }).waitFor();
  await pause(1200);
  await page.getByRole('button', { name: 'Try the demo' }).click();
  await page.getByRole('heading', { level: 1 }).waitFor();
  await pause(3500); // cards rise in, numbers count up, the chart draws itself

  await menu.getByRole('link', { name: 'Log' }).click();
  const form = page.getByRole('form', { name: 'New fill-up' });
  await form.waitFor();
  await pause(1000);
  for (const [label, text] of [
    ['Distance (km)', '642'],
    ['Liters', '41.5'],
    ['Price per liter (₪)', '7.12'],
    ['Notes (optional)', NOTE],
  ]) {
    await form.getByLabel(label).click();
    await form.getByLabel(label).pressSequentially(text, { delay: 70 });
    await pause(250);
  }
  await pause(500);
  await form.getByRole('button', { name: 'Add fill-up' }).click();
  await pause(3000); // the message and the new row's glow

  await menu.getByRole('link', { name: 'Dashboard' }).click();
  await page.getByRole('heading', { level: 1 }).waitFor();
  await pause(3500);

  // The demo's second car: charges in kWh, efficiency in kWh/100 km
  await page
    .getByRole('complementary')
    .getByRole('combobox', { name: 'Car' })
    .selectOption({ label: 'Electric car' });
  await page.getByRole('heading', { name: 'Recent charges' }).waitFor();
  await pause(3500);

  await page.getByRole('button', { name: 'Switch to dark mode' }).first().click();
  await pause(2500);
} finally {
  // Put the demo data back: delete the fill-up added above
  const list = await (await page.request.get('/api/entries/')).json();
  for (const entry of list.entries ?? []) {
    if (entry.notes === NOTE) await page.request.delete(`/api/entries/${entry.id}`);
  }
  await context.close(); // writes the video
  await browser.close();
}

const video = path.join(work, 'demo.webm');
renameSync(await page.video().path(), video);

// Two passes in one: a palette made from this video, then the GIF drawn with it
// (10 frames a second, 960 px wide: readable text, a file small enough for a README)
const filters =
  'fps=10,scale=960:-1:flags=lanczos,split[a][b];' +
  '[a]palettegen=max_colors=96:stats_mode=diff[p];' +
  '[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle';
execFileSync(
  'docker',
  [
    'run',
    '--rm',
    '-v',
    `${work}:/w`,
    'alpine:3.25',
    'sh',
    '-c',
    `apk add --no-cache -q ffmpeg >/dev/null 2>&1 && ffmpeg -loglevel error -y -ss 0.4 -i /w/demo.webm -vf "${filters}" -loop 0 /w/demo.gif`,
  ],
  { stdio: 'inherit', env: { ...process.env, MSYS_NO_PATHCONV: '1' } },
);
renameSync(path.join(work, 'demo.gif'), OUTPUT);
rmSync(work, { recursive: true, force: true });
console.log(`Wrote ${OUTPUT} (${(statSync(OUTPUT).size / 1024 / 1024).toFixed(1)} MB)`);
