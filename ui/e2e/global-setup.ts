// Runs once before the browser tests: is the app up, and is the sign-in
// rate limit off? Stops with a clear message instead of dozens of failures.
import { request, type FullConfig } from '@playwright/test';

export default async function globalSetup(config: FullConfig): Promise<void> {
  const baseURL = config.projects[0].use.baseURL ?? 'http://localhost';
  const api = await request.newContext({ baseURL });
  try {
    const health = await api.get('/api/health').catch(() => null);
    if (!health?.ok()) {
      throw new Error(
        `TankIQ is not reachable at ${baseURL}. Start it from the repo root with:\n` +
          '  TANKIQ_RATE_LIMIT=off docker compose up -d --build',
      );
    }
    // Six wrong sign-ins: with the limit on (5 per minute), the sixth gets 429
    for (let attempt = 0; attempt < 6; attempt += 1) {
      const response = await api.post('/api/auth/login', {
        data: { login: 'e2e-rate-limit-probe', password: 'not a real password' },
      });
      if (response.status() === 429) {
        throw new Error(
          'The sign-in rate limit is on, and the browser tests sign in many times a minute.\n' +
            'Restart the backend without it (from the repo root), then wait a minute:\n' +
            '  TANKIQ_RATE_LIMIT=off docker compose up -d backend\n' +
            'Afterwards, `docker compose up -d backend` turns it back on.',
        );
      }
    }
  } finally {
    await api.dispose();
  }
}
