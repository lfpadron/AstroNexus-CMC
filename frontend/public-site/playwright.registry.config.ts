import { defineConfig } from '@playwright/test';
import { resolve, basename } from 'node:path';
import { readFileSync } from 'node:fs';
import { evidenceDirectory } from './tests/evidence';
process.env.ASTRONEXUS_DEMO_REFERENCE ??= '.cache/f13-active-demo.json';
const reference = JSON.parse(readFileSync(resolve('../..', process.env.ASTRONEXUS_DEMO_REFERENCE), 'utf8'));

export default defineConfig({
  testDir: './tests', testMatch: '**/registry.spec.ts', workers: 1, retries: 0,
  timeout: 300000, expect: { timeout: 10000 },
  outputDir: resolve(reference.directory, 'browser-results', basename(evidenceDirectory)),
  reporter: [['list'], ['json', { outputFile: `${evidenceDirectory}/playwright-registry.json` }]],
  use: {
    baseURL: 'http://127.0.0.1:8001', browserName: 'chromium', timezoneId: 'America/Mexico_City',
    screenshot: 'off', trace: 'off', video: 'off', viewport: { width: 1440, height: 1000 },
    actionTimeout: 15000, navigationTimeout: 30000,
  },
  webServer: {
    command: `"${resolve('../../.venv/Scripts/python.exe')}" "${resolve('../../tests/run_identity_demo.py')}"`,
    url: 'http://127.0.0.1:8001/api/v1/health/ready/', reuseExistingServer: false,
  },
});
