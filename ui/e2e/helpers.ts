// Shared helpers for the browser tests: throwaway accounts, signing in, data.
import { execFileSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import type { APIRequestContext, APIResponse, Page } from '@playwright/test';

/** The repository root (this file is in ui/e2e). */
export const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');

export interface TestUser {
  username: string;
  email: string;
  password: string;
}

/**
 * Create a throwaway account with the backend's command line, inside the
 * running Docker stack (there is no sign-up page).
 */
export function createUser(label: string): TestUser {
  const suffix = randomBytes(3).toString('hex');
  const username = `e2e-${label}-${suffix}`;
  const user = {
    username,
    email: `${username}@example.com`,
    password: `e2e password ${randomBytes(6).toString('hex')}`,
  };
  execFileSync(
    'docker',
    [
      'compose',
      'exec',
      '-T',
      'backend',
      'python',
      '-m',
      'app.cli',
      'create-user',
      '--username',
      user.username,
      '--email',
      user.email,
      '--password-stdin',
    ],
    { cwd: REPO_ROOT, input: `${user.password}\n`, stdio: ['pipe', 'ignore', 'inherit'] },
  );
  return user;
}

/**
 * Send an API request, and when nginx answers 429 (too many requests), wait a
 * second and send it again (up to three times). nginx allows 10 requests a
 * second in bursts of 20 (nginx.conf) and stays on in the tests, so a test
 * that sends several calls right after a page load can go over it.
 */
export async function paced(send: () => Promise<APIResponse>): Promise<APIResponse> {
  for (let attempt = 1; ; attempt++) {
    const response = await send();
    if (response.status() !== 429 || attempt === 3) return response;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}

/** Sign in through the API; the cookie lands in the request's browser context. */
export async function signInByApi(request: APIRequestContext, user: TestUser): Promise<void> {
  const response = await paced(() =>
    request.post('/api/auth/login', {
      data: { login: user.username, password: user.password },
    }),
  );
  if (!response.ok()) throw new Error(`Sign-in failed for ${user.username}: ${response.status()}`);
}

/** Sign in through the sign-in page, as a person would. */
export async function signInByForm(page: Page, login: string, password: string): Promise<void> {
  await page.getByLabel('Username or email').fill(login);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
}

/**
 * Delete a test account (sign in, then DELETE /api/account). Quietly does
 * nothing when the test already deleted it or changed its password.
 */
export async function deleteUser(request: APIRequestContext, user: TestUser): Promise<void> {
  const login = await request.post('/api/auth/login', {
    data: { login: user.username, password: user.password },
  });
  if (!login.ok()) return;
  await request.delete('/api/account', { data: { password: user.password } });
}

/** The 108 sample fill-ups from sample_data/fuel_log_sample.csv, as API rows. */
export function sampleEntries(): Record<string, string | number>[] {
  const csv = readFileSync(path.join(REPO_ROOT, 'sample_data', 'fuel_log_sample.csv'), 'utf8');
  return csv
    .trim()
    .split(/\r?\n/)
    .slice(1)
    .map((line) => {
      const [date, distance, liters, price, notes] = line.split(',');
      return {
        date,
        distance: Number(distance),
        liters: Number(liters),
        price_per_liter: Number(price),
        notes: notes ?? '',
      };
    });
}

/** Import the sample fill-ups into the signed-in account. */
export async function importSampleEntries(request: APIRequestContext): Promise<number> {
  const response = await request.post('/api/entries/bulk', { data: sampleEntries() });
  const body = (await response.json()) as { imported: number };
  return body.imported;
}
