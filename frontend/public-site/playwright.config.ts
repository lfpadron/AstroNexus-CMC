import { defineConfig } from '@playwright/test';
import { evidenceDirectory } from './tests/evidence';

export default defineConfig({
  testDir: './tests',
  testIgnore: ['**/*.test.mjs', '**/catalog.spec.ts', '**/identity.spec.ts', '**/registry.spec.ts', '**/tickets.spec.ts', '**/documents.spec.ts', '**/preview*.spec.ts'],
  outputDir: `${evidenceDirectory}/accessibility/test-results`,
  reporter: [['list'], ['json', { outputFile: `${evidenceDirectory}/accessibility/playwright-public.json` }]],
  use: { baseURL: 'http://127.0.0.1:4321', browserName: 'chromium', screenshot: 'only-on-failure' },
  webServer: { command: 'npm run preview -- --port 4321', url: 'http://127.0.0.1:4321', reuseExistingServer: false },
});
