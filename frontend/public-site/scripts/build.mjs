import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { loadInstitution } from '../src/lib/institution.mjs';
import { portalLinks } from '../src/lib/portal.mjs';

try {
  const config = loadInstitution({ mode: process.argv[2] ?? process.env.SITE_MODE });
  portalLinks(config);
  const pkg = JSON.parse(readFileSync(new URL('../node_modules/astro/package.json', import.meta.url), 'utf8'));
  const bin = typeof pkg.bin === 'string' ? pkg.bin : pkg.bin.astro;
  const result = spawnSync(process.execPath, [fileURLToPath(new URL(`../node_modules/astro/${bin}`, import.meta.url)), 'build'], { stdio: 'inherit', env: { ...process.env, SITE_MODE: config.mode, ASTRO_TELEMETRY_DISABLED: '1' } });
  process.exitCode = result.status ?? 1;
} catch (error) { console.error(error.message); process.exitCode = 1; }
