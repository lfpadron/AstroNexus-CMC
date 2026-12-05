import { defineConfig } from '@playwright/test';
import { resolve } from 'node:path';

export default defineConfig({
  testDir: './tests',
  testMatch: '**/catalog.spec.ts',
  outputDir: '../../reports/F1.2/regression/accessibility/test-results',
  reporter: [['list'], ['json', { outputFile: '../../reports/F1.2/regression/accessibility/playwright.json' }]],
  use: { baseURL: 'http://127.0.0.1:8000', browserName: 'chromium' },
  webServer: {
    command: `"${resolve(process.platform === 'win32' ? '../../.venv/Scripts/python.exe' : '../../.venv/bin/python')}" "${resolve('../../backend/manage.py')}" run_catalog_demo`,
    url: 'http://127.0.0.1:8000/api/v1/health/live/',
    reuseExistingServer: false,
  },
});
