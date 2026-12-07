// Installable app (PWA): the web app manifest, its icons and the service worker.
import { test, expect } from '@playwright/test';
import { createUser, deleteUser, importSampleEntries, signInByApi, type TestUser } from './helpers';

interface Manifest {
  name: string;
  short_name: string;
  start_url: string;
  display: string;
  theme_color: string;
  icons: { src: string; sizes: string; purpose?: string }[];
}

let user: TestUser;

test.beforeAll(async ({ request }) => {
  user = createUser('pwa');
  await signInByApi(request, user);
  await importSampleEntries(request);
});

test.afterAll(async ({ request }) => {
  await deleteUser(request, user);
});

test('the page links a manifest an installed app can be made from, with working icons', async ({
  page,
  request,
}) => {
  await page.goto('/login');
  const href = await page.locator('link[rel="manifest"]').getAttribute('href');
  expect(href).toBeTruthy();

  const response = await request.get(href!);
  expect(response.ok()).toBe(true);
  expect(response.headers()['content-type']).toContain('manifest+json');
  const manifest = (await response.json()) as Manifest;
  expect(manifest).toMatchObject({
    name: 'TankIQ',
    short_name: 'TankIQ',
    start_url: '/',
    display: 'standalone',
  });
  // What Chrome needs to offer "Install": a 192 and a 512 px icon; Android
  // also uses a maskable one, cropped to its own shape
  const sizes = manifest.icons.map((icon) => icon.sizes);
  expect(sizes).toEqual(expect.arrayContaining(['192x192', '512x512']));
  expect(manifest.icons.some((icon) => icon.purpose === 'maskable')).toBe(true);

  const iconPaths = [
    ...manifest.icons.map((icon) => icon.src),
    (await page.locator('link[rel="apple-touch-icon"]').getAttribute('href'))!,
  ];
  for (const src of iconPaths) {
    const icon = await request.get(src);
    expect(icon.ok(), src).toBe(true);
    expect(icon.headers()['content-type'], src).toBe('image/png');
  }
});

test('the service worker takes over, but the API always goes to the server', async ({ page }) => {
  await signInByApi(page.request, user);
  await page.goto('/');
  // The service worker installs in the background and takes control of the page
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
      await new Promise((resolve) =>
        navigator.serviceWorker.addEventListener('controllerchange', resolve, { once: true }),
      );
    }
  });

  // Reloaded: the page comes from the service worker's cache, the data from the server
  const fromWorker: string[] = [];
  const apiFromWorker: string[] = [];
  const apiRequests: string[] = [];
  page.on('response', (response) => {
    const url = new URL(response.url());
    if (url.pathname.startsWith('/api/')) apiRequests.push(url.pathname);
    if (!response.fromServiceWorker()) return;
    if (url.pathname.startsWith('/api/')) apiFromWorker.push(url.pathname);
    else fromWorker.push(url.pathname);
  });
  await page.reload();
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await page.waitForLoadState('networkidle');

  // The page (the app sends / on to /dashboard) and its script, from the cache
  expect(fromWorker).toContain(new URL(page.url()).pathname);
  expect(fromWorker.some((path) => path.startsWith('/assets/') && path.endsWith('.js'))).toBe(true);
  // ... while the data was fetched, and not from the cache
  expect(apiRequests.length).toBeGreaterThan(0);
  expect(apiFromWorker).toEqual([]);
});

test('files that must not be stale are checked on every visit; built files are kept', async ({
  request,
}) => {
  for (const path of ['/', '/index.html', '/sw.js', '/registerSW.js', '/manifest.webmanifest']) {
    const response = await request.get(path);
    expect(response.ok(), path).toBe(true);
    expect(response.headers()['cache-control'], path).toBe('no-cache');
    // The caching rules must not drop the security headers
    expect(response.headers()['content-security-policy'], path).toContain("default-src 'self'");
  }

  const html = await (await request.get('/')).text();
  const script = html.match(/src="(\/assets\/[^"]+\.js)"/)?.[1];
  expect(script).toBeTruthy();
  const asset = await request.get(script!);
  expect(asset.headers()['cache-control']).toBe('max-age=31536000');
  expect(asset.headers()['content-security-policy']).toContain("default-src 'self'");
});

test('the browser itself finds nothing that stops the app from being installed', async ({
  page,
}) => {
  await page.goto('/login');
  await page.evaluate(() => navigator.serviceWorker.ready);
  // The check behind Chrome's and Edge's "Install app" (DevTools > Application > Manifest)
  const cdp = await page.context().newCDPSession(page);
  const { installabilityErrors } = (await cdp.send('Page.getInstallabilityErrors')) as {
    installabilityErrors: { errorId: string }[];
  };
  // Playwright's browser is a private window, where nothing can be installed:
  // that is about the test, not the app
  const errors = installabilityErrors.map((error) => error.errorId);
  expect(errors.filter((id) => id !== 'in-incognito')).toEqual([]);
});
