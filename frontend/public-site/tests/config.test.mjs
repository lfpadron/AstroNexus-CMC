import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { loadInstitution, validateInstitution, institutionPath, safeLink, validateSchema } from '../src/lib/institution.mjs';
import { inspectOutput } from '../scripts/check-dist.mjs';

const base = () => JSON.parse(readFileSync(institutionPath, 'utf8'));
const fixtureRoot = fileURLToPath(new URL('../.cache/content-fixture/', import.meta.url));
const fixturePublic = resolve(fixtureRoot, 'public');
mkdirSync(resolve(fixturePublic, 'assets/institution'), { recursive: true });
writeFileSync(resolve(fixturePublic, 'assets/institution/synthetic.svg'), '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><title>Recurso sintético de prueba</title><rect width="32" height="32" fill="#165772"/></svg>');

function complete() {
  const value = base();
  value.mode = 'PUBLICATION';
  value.publicationAuthorization = { approved: true, reference: 'SYNTHETIC-TEST-ONLY', approvedAt: '2026-12-04T12:00:00Z' };
  value.content.status = value.brand.status = 'confirmed';
  for (const resource of [value.brand.logo, value.brand.favicon, ...value.photos]) Object.assign(resource, { status: 'confirmed', src: '/assets/institution/synthetic.svg', alt: 'Recurso sintético exclusivo de prueba' });
  for (const photo of value.photos) photo.caption = 'Recurso sintético exclusivo de validación';
  value.location.address = { status: 'confirmed', lines: ['Dirección sintética de prueba'] };
  value.contacts.phone = { status: 'confirmed', value: '+525500000000' };
  value.contacts.email = { status: 'confirmed', value: 'synthetic@example.invalid' };
  value.privacy = { status: 'confirmed', title: 'Aviso de prueba', paragraphs: ['Texto sintético de prueba; no es aviso institucional.'] };
  value.domain = { status: 'confirmed', value: 'https://synthetic.example.invalid/' };
  return value;
}

test('HP-016/017 DEMO accepts identified pending institutional data', () => assert.equal(loadInstitution().mode, 'DEMO'));
test('HP-018 PUBLICATION rejects actual incomplete content and missing authorization', () => {
  const errors = validateInstitution(base(), { mode: 'PUBLICATION' });
  assert.ok(errors.length >= 8);
  assert.ok(errors.some(error => error.includes('Autorización')));
  assert.ok(errors.some(error => error.includes('privacidad')));
  const withPendingCaption = complete();
  withPendingCaption.photos[0].caption = 'Fotografía institucional pendiente de autorización';
  assert.ok(validateInstitution(withPendingCaption, { publicDir: fixturePublic }).some(error => error.includes('leyenda provisional')));
});
test('HP-018 complete synthetic configuration passes without deployment', () => assert.deepEqual(validateInstitution(complete(), { publicDir: fixturePublic }), []));
test('HP-002/003 alternate institution resources and identity need no component edits', () => {
  const value = complete(); value.name = 'Institución sintética'; value.shortName = 'TEST';
  value.brand.colors.primary = '#123456'; value.technology.visible = false;
  assert.deepEqual(validateInstitution(value, { publicDir: fixturePublic }), []);
});
test('HP-004 invalid confirmed phone and email are rejected', () => {
  const value = base(); value.contacts.phone = { status: 'confirmed', value: 'pending' }; value.contacts.email = { status: 'confirmed', value: 'bad\r\n@example.invalid' };
  assert.equal(validateInstitution(value).filter(error => error.includes('contacts.')).length, 2);
});
test('HP-016 unknown fields, missing names and malformed theme are rejected', () => {
  const value = base(); delete value.name; value.secret = 'synthetic'; value.brand.colors.primary = 'red; background:url(external)';
  assert.ok(validateInstitution(value).length >= 3);
});
test('HP-021 external assets and path traversal are rejected', () => {
  for (const src of ['https://example.invalid/photo.png', '/assets/institution/../../private.png', '//example.invalid/photo.png']) {
    const value = base(); value.photos[0].src = src; assert.ok(validateInstitution(value).length > 0);
  }
});
test('HP-003 confirmed resource requires real local file and descriptive alternative', () => {
  const value = base(); value.photos[0] = { ...value.photos[0], status: 'confirmed', src: '/assets/institution/missing.png', alt: '' };
  assert.ok(validateInstitution(value).length >= 2);
});
test('HP-005/006 unsafe or empty access links are rejected', () => {
  for (const value of ['', '#', '//example.invalid', 'javascript:alert(1)', '/a\\b', '/a/../private', 'https://user:secret@example.invalid']) assert.equal(safeLink(value), false);
  assert.equal(safeLink('/acceso/'), true); assert.equal(safeLink('https://synthetic.example.invalid/'), true);
});
test('HP-022 invalid canonical domain is rejected', () => {
  for (const domain of ['http://example.invalid', 'https://example.invalid/path', 'https://user:secret@example.invalid']) {
    const value = base(); value.domain.value = domain; assert.ok(validateInstitution(value).length > 0);
  }
});
test('HP-016 schema implementation fails closed on unsupported keywords', () => assert.throws(() => validateSchema({}, { unsupported: true }), /Unsupported/));
test('HP-019/021 static build contains only public assets and no active scripts/forms', () => {
  const result = inspectOutput(fileURLToPath(new URL('../dist/', import.meta.url))); assert.deepEqual(result.findings, []);
  assert.ok(result.files.some(file => file.path === 'acceso/index.html'));
});

test('HP-003/018 synthetic PUBLICATION builds in isolation with substituted assets and identity', () => {
  const value = complete();
  value.name = 'Institución sintética de prueba';
  value.content.about = 'Contenido sintético exclusivo de validación.';
  value.photos[0].caption = 'Recurso sintético exclusivo de validación';
  const config = resolve(fixtureRoot, 'synthetic-config.json');
  const destination = resolve(fixtureRoot, 'built');
  writeFileSync(config, JSON.stringify(value));
  const result = spawnSync(process.execPath, ['scripts/build.mjs', 'PUBLICATION'], {
    encoding: 'utf8', env: { ...process.env, INSTITUTION_CONFIG: config, INSTITUTION_PUBLIC_DIR: fixturePublic, SITE_OUTPUT_DIR: destination, ASTRO_TELEMETRY_DISABLED: '1' },
  });
  assert.equal(result.status, 0, result.stderr);
  const html = readFileSync(resolve(destination, 'index.html'), 'utf8');
  assert.ok(html.includes(value.name));
  assert.ok(html.includes('/assets/institution/synthetic.svg'));
  assert.ok(html.includes('https://synthetic.example.invalid/'));
  assert.ok(!html.includes('Contenido e identidad provisionales'));
  assert.equal(base().mode, 'DEMO');
});
