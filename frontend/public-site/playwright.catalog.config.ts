import { defineConfig } from '@playwright/test';
import { resolve } from 'node:path';
import { evidenceDirectory } from './tests/evidence';

export default defineConfig({
  testDir: './tests',
  testMatch: '**/catalog.spec.ts',
  outputDir: `${evidenceDirectory}/accessibility/test-results`,
  reporter: [['list'], ['json', { outputFile: `${evidenceDirectory}/accessibility/playwright-catalog.json` }]],
  use: { baseURL: 'http://127.0.0.1:8000', browserName: 'chromium' },
  webServer: {
    command: `"${resolve(process.platform === 'win32' ? '../../.venv/Scripts/python.exe' : '../../.venv/bin/python')}" "${resolve('../../backend/manage.py')}" run_catalog_demo`,
    url: 'http://127.0.0.1:8000/api/v1/health/live/',
    reuseExistingServer: false,
  },
});
