import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  reporter: [['list'], ['json', { outputFile: '../../reports/playwright.json' }]],
  use: { baseURL: 'http://127.0.0.1:4321', browserName: 'chromium', screenshot: 'only-on-failure' },
  webServer: { command: 'npm run preview -- --port 4321', url: 'http://127.0.0.1:4321', reuseExistingServer: false },
});
