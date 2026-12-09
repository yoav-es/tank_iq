// Vitest: unit tests for plain TypeScript (no browser), e.g. src/utils/units.test.ts.
// `npm run test:unit` runs them. The Playwright tests in e2e/ are separate.
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['src/**/*.test.ts'],
    environment: 'node',
  },
});
