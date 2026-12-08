// Units and currency (the vehicle on the Account page): numbers are stored in
// km, litres and price per litre, and shown and typed in the user's units.
//
// One fill-up of 100 km, 10 L at 2.00 per litre (10 km/L) is, worked out by hand:
//   miles: 62.1 mi;  US gallons: 2.64 gal, 7.57 per gallon, 23.5 mpg;
//   UK gallons: 28.2 mpg;  litres per 100 km: 10.0 L/100 km
import { test, expect, type APIRequestContext, type Page } from '@playwright/test';
import { createUser, deleteUser, paced, signInByApi, type TestUser } from './helpers';

let user: TestUser;

const METRIC = {
  name: 'My car',
  distance_unit: 'km',
  amount_unit: 'L',
  efficiency_unit: 'km_per_l',
  currency: 'ILS',
};

/** Change the user's first (and only) car */
async function setVehicle(request: APIRequestContext, changes: Partial<typeof METRIC>) {
  const [car] = (await (await paced(() => request.get('/api/vehicles'))).json()) as {
    id: number;
  }[];
  const response = await paced(() =>
    request.put(`/api/vehicles/${car.id}`, { data: { ...METRIC, ...changes } }),
  );
  expect(response.ok()).toBe(true);
}

async function addEntry(request: APIRequestContext, data: Record<string, unknown>) {
  const response = await paced(() =>
    request.post('/api/entries/', {
      data: { date: '2025-06-01', amount: 10, price_per_unit: 2, distance: 100, ...data },
    }),
  );
  expect(response.ok()).toBe(true);
}

async function entries(request: APIRequestContext) {
  const response = await paced(() => request.get('/api/entries/'));
  return (await response.json()).entries as Record<string, number | string | null>[];
}

/** Start every test with no entries and the metric units */
async function reset(page: Page) {
  await signInByApi(page.request, user);
  // One request for all entries, and paced: nginx allows short bursts of about 20 requests
  const purge = await paced(() =>
    page.request.delete('/api/entries/', { data: { password: user.password } }),
  );
  expect(purge.ok()).toBe(true);
  await setVehicle(page.request, {});
}

test.beforeAll(() => {
  user = createUser('units');
});

test.afterAll(async ({ request }) => {
  await deleteUser(request, user);
});

test.beforeEach(async ({ page }) => {
  await reset(page);
});

test('a new account shows kilometres, litres, km/L and shekels', async ({ page }) => {
  await addEntry(page.request, {});
  await page.goto('/log');
  const row = page.getByRole('row', { name: /1 Jun 2025/ });
  await expect(row).toContainText('100 km');
  await expect(row).toContainText('₪2.00');
  await expect(row).toContainText('10.0 km/L');
});

test('the units are chosen on the Account page and every page follows', async ({ page }) => {
  await addEntry(page.request, {});
  await page.goto('/account');
  const card = page.getByRole('form', { name: 'Your car' });
  await card.getByLabel('Name').fill('Pickup');
  await card.getByLabel('Distance').selectOption({ label: 'Miles (mi)' });
  await card.getByLabel('Fuel').selectOption({ label: 'US gallons (gal)' });
  await card.getByLabel('Efficiency').selectOption({ label: 'Miles per US gallon (mpg)' });
  await card.getByLabel('Currency').selectOption('USD');
  await card.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toContainText('Saved');

  // Log: the table and its headings
  await page.goto('/log');
  await expect(page.getByRole('columnheader', { name: 'Gallons' })).toBeVisible();
  await expect(page.getByRole('columnheader', { name: 'Price/gal' })).toBeVisible();
  const row = page.getByRole('row', { name: /1 Jun 2025/ });
  await expect(row).toContainText('62.1 mi');
  await expect(row).toContainText('2.64');
  await expect(row).toContainText('$7.57');
  await expect(row).toContainText('$20.00'); // the total is the same amount
  await expect(row).toContainText('23.5 mpg');

  // The form takes the same units
  const form = page.getByRole('form', { name: 'New fill-up' });
  await expect(form.getByLabel('Distance (mi)')).toBeVisible();
  await expect(form.getByLabel('Gallons')).toBeVisible();
  await expect(form.getByLabel('Price per gallon ($)')).toBeVisible();

  // Dashboard and Statistics
  await page.goto('/dashboard');
  await expect(page.locator('.dashboard__hero')).toContainText('mpg');
  await expect(page.getByText('Distance driven')).toBeVisible();
  // The unit is spaced from the number by CSS, not a space character
  await expect(page.locator('.dashboard__tiles')).toContainText(/Distance driven62\s*mi/);
  await page.goto('/stats');
  await expect(page.locator('.stats__sentence')).toContainText('you drove 62 mi');
  await expect(page.locator('.stats__sentence')).toContainText('23.52 mpg');
  await expect(page.locator('.stats__sentence')).toContainText('$20.00');

  // The stored entry did not change
  const [stored] = await entries(page.request);
  expect(stored).toMatchObject({ distance: 100, amount: 10, price_per_unit: 2 });
});

test('a fill-up typed in miles and gallons is stored in km and litres', async ({ page }) => {
  await setVehicle(page.request, {
    distance_unit: 'mi',
    amount_unit: 'gal_us',
    efficiency_unit: 'mpg_us',
    currency: 'USD',
  });
  await page.goto('/log');
  const form = page.getByRole('form', { name: 'New fill-up' });
  await form.getByLabel('Date').fill('2025-06-01');
  await form.getByLabel('Distance (mi)').fill('100');
  await form.getByLabel('Gallons').fill('4');
  await form.getByLabel('Price per gallon ($)').fill('3.50');
  await form.getByRole('button', { name: 'Add fill-up' }).click();
  // 100 mi / 4 gal = 25 mpg
  await expect(page.getByRole('status')).toContainText('Fill-up added: 25.0 mpg');

  const [stored] = await entries(page.request);
  expect(stored.distance).toBeCloseTo(160.93, 2);
  expect(stored.amount).toBeCloseTo(15.142, 3);
  expect(stored.price_per_unit).toBeCloseTo(0.9246, 4);

  // Editing shows the values back in miles and gallons
  await page.getByRole('button', { name: 'Edit fill-up of 1 Jun 2025' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByLabel('Distance (mi)')).toHaveValue('100');
  await expect(dialog.getByLabel('Gallons')).toHaveValue('4');
  await expect(dialog.getByLabel('Price per gallon ($)')).toHaveValue('3.5');
});

test('UK gallons and litres per 100 km', async ({ page }) => {
  await addEntry(page.request, {});
  await setVehicle(page.request, { efficiency_unit: 'mpg_uk' });
  await page.goto('/log');
  await expect(page.getByRole('row', { name: /1 Jun 2025/ })).toContainText('28.2 mpg');

  await setVehicle(page.request, { efficiency_unit: 'l_per_100km' });
  await page.goto('/log');
  await expect(page.getByRole('row', { name: /1 Jun 2025/ })).toContainText('10.0 L/100 km');
});

test('in litres per 100 km the lower number is the better one', async ({ page }) => {
  // 10 km/L (10.0 L/100 km) and 20 km/L (5.0 L/100 km): the average is 15 km/L
  await addEntry(page.request, { date: '2025-06-01' });
  await addEntry(page.request, { date: '2025-06-10', distance: 200 });
  await setVehicle(page.request, { efficiency_unit: 'l_per_100km' });
  await page.goto('/log');

  const thrifty = page.getByRole('row', { name: /10 Jun 2025/ });
  await expect(thrifty).toContainText('5.0 L/100 km');
  await expect(thrifty).toContainText('better than your average');
  const thirsty = page.getByRole('row', { name: /1 Jun 2025/ });
  await expect(thirsty).toContainText('10.0 L/100 km');
  await expect(thirsty).not.toContainText('better than your average');

  // "Best efficiency" puts the lowest L/100 km first
  await page.getByLabel('Sort by').selectOption({ label: 'Best efficiency' });
  await expect(page.locator('tbody tr').first()).toContainText('5.0 L/100 km');
});

test('the odometer error names the reading in miles', async ({ page }) => {
  await setVehicle(page.request, { distance_unit: 'mi' });
  await addEntry(page.request, { date: '2025-06-01', odometer: 16093.44 }); // 10,000 mi
  await page.goto('/log');
  const form = page.getByRole('form', { name: 'New fill-up' });
  await form.getByLabel('Date').fill('2025-06-10');
  await form.getByLabel('Odometer (mi)').fill('9000');
  await form.getByLabel('Distance (mi)').fill('100');
  await form.getByLabel('Liters').fill('10');
  await form.getByLabel('Price per liter (₪)').fill('2');
  await form.getByRole('button', { name: 'Add fill-up' }).click();
  await expect(page.getByRole('status')).toContainText('higher than 10,000 mi');
});
