// More than one car: the Car picker in the menu, a log and units per car,
// adding and deleting cars on the Account page.
import { test, expect, type APIRequestContext, type Page } from '@playwright/test';
import { createUser, deleteUser, paced, signInByApi, type TestUser } from './helpers';

let user: TestUser;

interface Car {
  id: number;
  name: string;
}

async function cars(request: APIRequestContext): Promise<Car[]> {
  return (await (await paced(() => request.get('/api/vehicles'))).json()) as Car[];
}

/** Start every test with one car ("My car", metric) and no fill-ups. */
async function reset(page: Page) {
  await signInByApi(page.request, user);
  const [first, ...others] = await cars(page.request);
  for (const car of others) {
    const gone = await paced(() =>
      page.request.delete(`/api/vehicles/${car.id}`, { data: { password: user.password } }),
    );
    expect(gone.ok()).toBe(true);
  }
  const purge = await paced(() =>
    page.request.delete(`/api/entries/?vehicle_id=${first.id}`, {
      data: { password: user.password },
    }),
  );
  expect(purge.ok()).toBe(true);
  const metric = await paced(() =>
    page.request.put(`/api/vehicles/${first.id}`, {
      data: {
        name: 'My car',
        distance_unit: 'km',
        amount_unit: 'L',
        efficiency_unit: 'km_per_l',
        currency: 'ILS',
      },
    }),
  );
  expect(metric.ok()).toBe(true);
}

/** A fill-up through the form, on a car in km and litres */
async function addFillUp(page: Page, distance: string) {
  const form = page.getByRole('form', { name: 'New fill-up' });
  await form.getByLabel('Date').fill('2025-06-01');
  await form.getByLabel('Distance (km)').fill(distance);
  await form.getByLabel('Liters').fill('10');
  await form.getByLabel('Price per liter (₪)').fill('2');
  await form.getByRole('button', { name: 'Add fill-up' }).click();
  await expect(page.getByRole('status')).toContainText('Fill-up added');
}

const picker = (page: Page) =>
  page.getByRole('complementary').getByRole('combobox', { name: 'Car' });

test.beforeAll(() => {
  user = createUser('cars');
});

test.afterAll(async ({ request }) => {
  await deleteUser(request, user);
});

test.beforeEach(async ({ page }) => {
  await reset(page);
});

test('with one car there is no Car picker', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(page.getByRole('combobox', { name: 'Car' })).toHaveCount(0);
});

test('a car added on the Account page gets its own log', async ({ page }) => {
  await page.goto('/log');
  await addFillUp(page, '300');

  await page.goto('/account');
  const card = page.getByRole('form', { name: 'Your car' });
  await card.getByRole('button', { name: 'Add a car' }).click();
  await expect(page.getByRole('status')).toContainText('Added Car 2');
  // The new car is shown, and its name is ready to be typed over
  await expect(picker(page)).toHaveValue(String((await cars(page.request))[1].id));
  await card.getByLabel('Name').fill('Van');
  await card.getByRole('button', { name: 'Save' }).click();
  await expect(picker(page).locator('option:checked')).toHaveText('Van');

  // The van's log starts empty; its fill-up is not the first car's
  await page.goto('/log');
  await expect(page.getByRole('row', { name: /1 Jun 2025/ })).toHaveCount(0);
  await addFillUp(page, '500');
  await expect(page.getByRole('row', { name: /1 Jun 2025/ })).toContainText('500 km');

  await picker(page).selectOption({ label: 'My car' });
  const row = page.getByRole('row', { name: /1 Jun 2025/ });
  await expect(row).toContainText('300 km');
  await expect(row).not.toContainText('500 km');
});

test('each car keeps its own units, and the choice survives a reload', async ({ page }) => {
  const created = await paced(() =>
    page.request.post('/api/vehicles', {
      data: {
        name: 'Pickup',
        distance_unit: 'mi',
        amount_unit: 'gal_us',
        efficiency_unit: 'mpg_us',
        currency: 'USD',
      },
    }),
  );
  const pickup = (await created.json()) as Car;
  await paced(() =>
    page.request.post(`/api/entries/?vehicle_id=${pickup.id}`, {
      data: { date: '2025-06-01', distance: 160.9344, amount: 10, price_per_unit: 2 },
    }),
  );

  await page.goto('/log');
  await picker(page).selectOption({ label: 'Pickup' });
  const row = page.getByRole('row', { name: /1 Jun 2025/ });
  await expect(row).toContainText('100 mi');
  await expect(page.getByRole('form', { name: 'New fill-up' }).getByLabel('Gallons')).toBeVisible();

  await page.reload();
  await expect(picker(page).locator('option:checked')).toHaveText('Pickup');
  await expect(page.getByRole('row', { name: /1 Jun 2025/ })).toContainText('100 mi');

  await picker(page).selectOption({ label: 'My car' });
  await expect(page.getByRole('form', { name: 'New fill-up' }).getByLabel('Liters')).toBeVisible();
});

test('deleting a car asks for the password and deletes its fill-ups', async ({ page }) => {
  await paced(() => page.request.post('/api/vehicles', { data: { name: 'Old car' } }));
  await page.goto('/account');
  await picker(page).selectOption({ label: 'Old car' });

  await page.getByRole('button', { name: 'Delete this car' }).click();
  await expect(page.getByText('Delete Old car and all its fill-ups?')).toBeVisible();
  await page.getByLabel('Password', { exact: true }).fill(user.password);
  await page.getByRole('button', { name: 'Delete this car' }).last().click();
  await expect(page.getByRole('status')).toContainText('Old car and its fill-ups were deleted');

  // Back to one car: the picker and the button are gone
  await expect(page.getByRole('combobox', { name: 'Car' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Delete this car' })).toHaveCount(0);
  expect((await cars(page.request)).map((car) => car.name)).toEqual(['My car']);
});

test('an electric car logs charges in kWh, and its kind is fixed once it has one', async ({
  page,
}) => {
  await paced(() =>
    page.request.post('/api/vehicles', { data: { name: 'EV', energy: 'electric' } }),
  );
  await page.goto('/log');
  await picker(page).selectOption({ label: 'EV' });

  const form = page.getByRole('form', { name: 'New charge' });
  await form.getByLabel('Date').fill('2025-06-01');
  await form.getByLabel('Distance (km)').fill('200');
  await form.getByLabel('kWh', { exact: true }).fill('30');
  await form.getByLabel('Price per kWh (₪)').fill('0.64');
  await form.getByRole('button', { name: 'Add charge' }).click();
  await expect(page.getByRole('status')).toContainText('Charge added');
  const row = page.getByRole('row', { name: /1 Jun 2025/ });
  await expect(row).toContainText('30.00');
  await expect(row).toContainText('15.0 kWh/100 km');

  // The server keeps the car electric now that it has a charge
  const [, ev] = (await cars(page.request)) as (Car & Record<string, unknown>)[];
  const change = await paced(() =>
    page.request.put(`/api/vehicles/${ev.id}`, {
      data: { ...ev, energy: 'fuel', amount_unit: 'L', efficiency_unit: 'km_per_l' },
    }),
  );
  expect(change.status()).toBe(422);

  // The fuel car keeps its own wording
  await picker(page).selectOption({ label: 'My car' });
  await expect(page.getByRole('form', { name: 'New fill-up' })).toBeVisible();
});
