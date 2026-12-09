import { randomUUID } from 'node:crypto';
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const run = process.env.ASTRONEXUS_BROWSER_RUN ?? `${new Date().toISOString().replace(/[-:.]/g, '')}-${randomUUID().slice(0, 8)}`;
if (!/^[A-Za-z0-9_-]{1,80}$/.test(run)) throw new Error('Invalid evidence run identifier');
process.env.ASTRONEXUS_BROWSER_RUN = run;
const phase = process.env.ASTRONEXUS_EVIDENCE_PHASE ?? 'F3.1';
if (!['F3', 'F3.1'].includes(phase)) throw new Error('Invalid evidence phase');
export const evidenceDirectory = resolve(`../../reports/${phase}/runs`, run);
for (const name of ['accessibility', 'screenshots']) mkdirSync(resolve(evidenceDirectory, name), { recursive: true });
