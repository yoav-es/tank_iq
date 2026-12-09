// Scanning a fill-up from photos (ScanDialog.vue). The reader needs real
// photos, which are never in the repository, so the browser's calls to
// /api/scan are answered here; the backend's side is tested in
// tests/test_scan.py. What runs for real: the steps, shrinking the photo in
// the browser (with its metadata left behind) and filling in the form.
import { test, expect, type Page, type Request } from '@playwright/test';
import { createUser, deleteUser, signInByApi, type TestUser } from './helpers';

let user: TestUser;

test.beforeAll(async ({ request }) => {
  user = createUser('scan');
  await signInByApi(request, user);
});

test.afterAll(async ({ request }) => {
  await deleteUser(request, user);
});

test.beforeEach(async ({ page }) => {
  await signInByApi(page.request, user);
});

const nothing = { amount: null, price_per_unit: null, total: null, distance: null };

// The litres were read for sure, the price and total not: the price is left to type
const PART_OF_A_RECEIPT = {
  ...nothing,
  kind: 'receipt',
  amount: { value: 39.23, sure: true },
  price_per_unit: { value: 7.7, sure: false },
  total: { value: 302.07, sure: false },
};
const A_TRIP = { ...nothing, kind: 'trip', distance: { value: 722.9, sure: true } };
const NO_TRIP = { ...nothing, kind: 'trip', distance: { value: 722.9, sure: false } };

type Answers = Partial<Record<'receipt' | 'pump' | 'trip', object>>;

/** Answer the browser's scan calls; returns the photo requests it sent. */
async function fakeReader(page: Page, answers: Answers, available = true): Promise<Request[]> {
  const sent: Request[] = [];
  await page.route('**/api/scan', (route) => route.fulfill({ json: { available } }));
  await page.route('**/api/scan/*', async (route) => {
    sent.push(route.request());
    const kind = new URL(route.request().url()).pathname.split('/').pop() as keyof Answers;
    await route.fulfill({ json: answers[kind] });
  });
  return sent;
}

/** Choose a photo for one of the scan dialog's buttons. */
async function choosePhoto(page: Page, button: string, photo: Buffer): Promise<void> {
  const chooser = page.waitForEvent('filechooser');
  await page
    .getByRole('dialog', { name: 'Scan a fill-up' })
    .getByRole('button', { name: button })
    .click();
  await (await chooser).setFiles({ name: 'photo.jpg', mimeType: 'image/jpeg', buffer: photo });
}

/**
 * A JPEG with a fake location in its metadata (an Exif segment), drawn by the
 * browser: the copy that is sent must leave it behind.
 */
async function photoWithLocation(page: Page): Promise<Buffer> {
  const bytes = await page.evaluate(async () => {
    const canvas = document.createElement('canvas');
    canvas.width = 64;
    canvas.height = 48;
    const context = canvas.getContext('2d')!;
    context.fillStyle = '#808080';
    context.fillRect(0, 0, 64, 48);
    const blob = await new Promise<Blob>((done) => canvas.toBlob((b) => done(b!), 'image/jpeg'));
    return Array.from(new Uint8Array(await blob.arrayBuffer()));
  });
  const jpeg = Buffer.from(bytes);
  const payload = Buffer.from('Exif\0\0GPS-SECRET-32.0853,34.7818');
  const segment = Buffer.concat([
    Buffer.from([0xff, 0xe1, (payload.length + 2) >> 8, (payload.length + 2) & 0xff]),
    payload,
  ]);
  // Right after the start-of-image marker, where phones put it
  return Buffer.concat([jpeg.subarray(0, 2), segment, jpeg.subarray(2)]);
}

test('Scan: photos fill in the form, and what was not read is left to type', async ({ page }) => {
  const sent = await fakeReader(page, { receipt: PART_OF_A_RECEIPT, trip: A_TRIP });
  await page.goto('/log');
  const photo = await photoWithLocation(page);
  expect(photo.includes('GPS-SECRET')).toBe(true);

  await page.getByRole('button', { name: 'Scan photos' }).click();
  const scan = page.getByRole('dialog', { name: 'Scan a fill-up' });
  await expect(scan).toContainText('Step 1 of 2');

  // Step 1: the receipt, read in part
  await choosePhoto(page, 'Receipt', photo);
  await expect(scan.getByRole('status')).toHaveText(
    'Part of the receipt was read; type in the rest at the end.',
  );
  await expect(scan).toContainText('Step 2 of 2');

  // Step 2: the trip meter
  await choosePhoto(page, 'Trip meter', photo);

  // The usual form, filled in with what was sure; the price left to type, and said so
  await expect(scan).toBeHidden();
  const form = page.getByRole('dialog', { name: 'New fill-up' });
  await expect(form).toContainText('Filled in from your photos');
  await expect(form.getByLabel('Liters')).toHaveValue('39.23');
  await expect(form.getByLabel('Distance (km)')).toHaveValue('722.9');
  const price = form.getByLabel('Price per liter (₪)');
  await expect(price).toHaveValue('');
  await expect(price).toHaveAccessibleDescription('Not read from the photo: please type it in.');

  // What the browser sent: a fresh JPEG of each photo, without the location
  expect(sent.map((request) => new URL(request.url()).pathname)).toEqual([
    '/api/scan/receipt',
    '/api/scan/trip',
  ]);
  for (const request of sent) {
    const body = request.postDataBuffer()!;
    expect(request.headers()['content-type']).toBe('image/jpeg');
    expect([...body.subarray(0, 3)]).toEqual([0xff, 0xd8, 0xff]);
    expect(body.includes('GPS-SECRET')).toBe(false);
  }

  // Typed in, the note goes away; nothing is saved until Add
  await price.fill('7.7');
  await expect(price).not.toHaveAccessibleDescription(/Not read/);
  await form.getByRole('button', { name: 'Add fill-up' }).click();
  await expect(form).toBeHidden();
  await expect(page.getByRole('row', { name: /722\.9 km/ })).toBeVisible();
});

test('Scan: a photo with nothing read can be taken again, or typed in', async ({ page }) => {
  await fakeReader(page, { trip: NO_TRIP });
  await page.goto('/log');
  const photo = await photoWithLocation(page);
  await page.getByRole('button', { name: 'Scan photos' }).click();
  const scan = page.getByRole('dialog', { name: 'Scan a fill-up' });
  await scan.getByRole('button', { name: 'Type it in' }).click();

  await choosePhoto(page, 'Trip meter', photo);
  await expect(scan).toContainText('Nothing could be read from the trip meter.');
  await expect(scan).toContainText('Step 2 of 2');
  await scan.getByRole('button', { name: 'Type it in' }).click();
  await expect(page.getByRole('dialog', { name: 'New fill-up' })).toBeVisible();
});

test('Scan: a step can be typed in instead', async ({ page }) => {
  const sent = await fakeReader(page, {});
  await page.goto('/log');
  await page.getByRole('button', { name: 'Scan photos' }).click();
  const scan = page.getByRole('dialog', { name: 'Scan a fill-up' });
  await scan.getByRole('button', { name: 'Type it in' }).click();
  await expect(scan).toContainText('Step 2 of 2');
  await scan.getByRole('button', { name: 'Type it in' }).click();

  // Typed, not unread: nothing is highlighted
  const form = page.getByRole('dialog', { name: 'New fill-up' });
  await expect(form.getByLabel('Liters')).toHaveValue('');
  await expect(form.getByText('Not read from the photo')).toHaveCount(0);
  expect(sent).toEqual([]);
});

test('Scan: not offered when the server cannot read photos', async ({ page }) => {
  await fakeReader(page, {}, false);
  await page.goto('/log');
  await expect(page.getByRole('button', { name: 'Add fill-up' }).first()).toBeAttached();
  await expect(page.getByRole('button', { name: 'Scan photos' })).toHaveCount(0);
});
