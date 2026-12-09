import { defineConfig } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { evidenceDirectory } from './tests/evidence';
const reference = JSON.parse(readFileSync(resolve('../../.cache/preview/active.json'), 'utf8'));
export default defineConfig({
  testDir: './tests', testMatch: '**/preview*.spec.ts', workers: 1, retries: 0,
  timeout: 240000, expect: { timeout: 15000 },
  outputDir: resolve(reference.directory, 'browser-results', evidenceDirectory.split(/[\\/]/).pop()!),
  reporter: [['list'], ['json', { outputFile: `${evidenceDirectory}/playwright-preview.json` }]],
  use: { baseURL: reference.origin, browserName: 'chromium', timezoneId: 'America/Mexico_City',
    screenshot: 'off', trace: 'off', video: 'off', viewport: { width: 1440, height: 1000 },
    actionTimeout: 15000, navigationTimeout: 30000 },
});
