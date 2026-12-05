import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  testIgnore: ['**/config.test.mjs', '**/catalog.spec.ts'],
  outputDir: '../../reports/F1.2/regression/regression/accessibility/test-results',
  reporter: [['list'], ['json', { outputFile: '../../reports/F1.2/regression/regression/accessibility/playwright.json' }]],
  use: { baseURL: 'http://127.0.0.1:4321', browserName: 'chromium', screenshot: 'only-on-failure' },
  webServer: { command: 'npm run preview -- --port 4321', url: 'http://127.0.0.1:4321', reuseExistingServer: false },
});
