// Draws the app icons in public/ from the logo: the fuel pump (Lucide "fuel")
// in white on the deep-teal square. Run after changing the logo:
//   node scripts/make-icons.mjs   (PW_CHANNEL=msedge to use Edge instead of Playwright's Chromium)
import { writeFileSync } from 'node:fs';
import { chromium } from '@playwright/test';

const TEAL = '#0d3d38';
const PUMP = `
  <path d="M14 13h2a2 2 0 0 1 2 2v2a2 2 0 0 0 4 0v-6.998a2 2 0 0 0-.59-1.42L18 5" />
  <path d="M14 21V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v16" />
  <path d="M2 21h13" />
  <path d="M3 9h11" />`;

/**
 * The icon as SVG. `pump` is the pump's width as a share of the icon;
 * `radius` rounds the square's corners (0 for icons the system crops itself).
 */
function iconSvg(size, { pump, radius }) {
  const pumpSize = size * pump;
  const offset = (size - pumpSize) / 2;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
  <rect width="${size}" height="${size}" rx="${size * radius}" fill="${TEAL}" />
  <svg x="${offset}" y="${offset}" width="${pumpSize}" height="${pumpSize}" viewBox="0 0 24 24"
       fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${PUMP}
  </svg>
</svg>`;
}

const ICONS = [
  // Shown as is (browser tab, desktop): rounded corners, pump fills most of it
  { file: 'icon.svg', size: 512, pump: 0.6, radius: 0.22, svg: true },
  { file: 'icon-192.png', size: 192, pump: 0.6, radius: 0.22 },
  { file: 'icon-512.png', size: 512, pump: 0.6, radius: 0.22 },
  // Android crops "maskable" icons to its own shape (circle, squircle): full
  // square, pump inside the middle 80% that is always visible
  { file: 'icon-maskable-512.png', size: 512, pump: 0.46, radius: 0 },
  // iPhone home screen: iOS rounds the corners itself
  { file: 'apple-touch-icon.png', size: 180, pump: 0.56, radius: 0 },
];

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined });
const page = await browser.newPage();
for (const icon of ICONS) {
  const svg = iconSvg(icon.size, icon);
  const path = `public/${icon.file}`;
  if (icon.svg) {
    writeFileSync(path, svg + '\n');
  } else {
    await page.setViewportSize({ width: icon.size, height: icon.size });
    await page.setContent(`<style>html,body{margin:0;background:transparent}</style>${svg}`);
    await page.locator('svg').first().screenshot({ path, omitBackground: true });
  }
  console.log(`Wrote ${path}`);
}
await browser.close();
