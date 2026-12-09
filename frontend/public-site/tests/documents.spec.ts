import { test, expect, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { evidenceDirectory } from './evidence';

const reference = JSON.parse(readFileSync(resolve('../..', process.env.ASTRONEXUS_DEMO_REFERENCE ?? '.cache/f3-active-demo.json'), 'utf8'));
const fixture = JSON.parse(readFileSync(resolve(reference.directory, 'browser-document-fixture.json'), 'utf8'));
const examples = fixture.documents.examples;
const base = '/portal/documents/';

async function protectedInput(page: Page, name: string, value: string) {
  await page.evaluate(({ name, value }) => {
    const field = document.querySelector<HTMLInputElement>(`input[name="${name}"]`)!;
    field.value = value;
    field.dispatchEvent(new Event('input', { bubbles: true }));
  }, { name, value });
}
async function login(page: Page, key: string) {
  const user = fixture.users[key];
  await page.goto('/portal/login/');
  await protectedInput(page, 'email', user.email);
  await protectedInput(page, 'password', user.password);
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click();
  if (user.secret) {
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Verificación en dos pasos');
    const code = execFileSync(resolve('../../.venv/Scripts/python.exe'), ['-c', 'import sys,pyotp; print(pyotp.TOTP(sys.stdin.read()).now())'], { input: user.secret, encoding: 'utf8' }).trim();
    await protectedInput(page, 'code', code);
    await page.getByRole('button', { name: 'Verificar código', exact: true }).click();
  }
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Bienvenido');
}
async function inspect(page: Page, name: string) {
  const original = page.viewportSize();
  await inspectViewport(page, name);
  if (original && original.width >= 700) {
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await inspectViewport(page, name + '-mobile');
    await page.setViewportSize(original);
  }
}
async function inspectViewport(page: Page, name: string) {
  const path = resolve(evidenceDirectory, 'screenshots', name + '.png');
  const bytes = await page.screenshot({ path, fullPage: true, mask: [page.locator('[data-sensitive]'), page.locator('input[type=password]'), page.locator('[name=code]')], maskColor: '#345b60' });
  const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  const violations = result.violations.map(v => ({ id: v.id, impact: v.impact, targets: v.nodes.map(n => n.target) }));
  writeFileSync(`${evidenceDirectory}/accessibility/axe-${name}.json`, JSON.stringify({ status: violations.length ? 'FAIL' : 'PASS', violations, passes: result.passes.map(v => v.id), incomplete: result.incomplete.map(v => v.id), human_validation: 'NOT RUN' }, null, 2), { flag: 'wx' });
  writeFileSync(`${evidenceDirectory}/screenshots/${name}.json`, JSON.stringify({ path, context: name, viewport: page.viewportSize(), sha256: createHash('sha256').update(bytes).digest('hex'), synthetic_only: true }, null, 2), { flag: 'wx' });
  expect(violations).toEqual([]);
}
async function visit(page: Page, route: string, name: string) {
  expect((await page.goto(base + route))?.status()).toBe(200);
  await inspect(page, name);
}

test('F3-WEB-001 current list, search, pending and private file delivery', async ({ page }) => {
  await login(page, 'owner');
  await visit(page, '', 'documents-list');
  await visit(page, '?q=Reglamento', 'documents-search');
  await visit(page, 'pending/', 'documents-pending');
  await visit(page, `${examples.rules_v3}/`, 'document-current');
  expect(await page.locator('details').count()).toBe(0);
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Descargar rules-v3.pdf', exact: true }).click();
  expect((await download).suggestedFilename()).toBe('rules-v3.pdf');
  await page.goto(base + examples.rules_v3 + '/acknowledge/');
  const checkbox = page.getByLabel('Confirmo que leí esta versión del documento.', { exact: true });
  await expect(checkbox).not.toBeChecked();
  await inspect(page, 'document-acknowledgement');
  await checkbox.check();
  await page.getByRole('button', { name: 'Confirmar lectura de esta versión', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Lectura confirmada', exact: true })).toBeVisible();
});

test('F3-WEB-002 history remains explicitly authorized and restriction prevails', async ({ page }) => {
  await login(page, 'supervisor');
  await visit(page, `${examples.rules_v3}/`, 'document-history-collapsed');
  const summary = page.getByText('Historial autorizado de este documento', { exact: true });
  await summary.focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('details')).toHaveAttribute('open', '');
  await inspect(page, 'document-history-expanded');
  await visit(page, `${examples.rules_v1}/?history=1`, 'document-superseded');
  await visit(page, `${examples.revoked}/?history=1`, 'document-revoked-history');
  expect((await page.goto(base + examples.restricted + '/?history=1'))?.status()).toBe(403);
  await inspect(page, 'document-restricted-denial');
});

test('F3-WEB-003 financial periods, metrics and nominal export', async ({ page }) => {
  await login(page, 'supervisor');
  await visit(page, '?q=financiero', 'document-periods');
  await visit(page, `${examples.finance_correction}/`, 'document-period-correction');
  await visit(page, `${examples.rules_v3}/metrics/`, 'document-reading-metrics');
  await visit(page, `${examples.rules_v3}/export/`, 'document-export-form');
  await page.getByLabel('Incluir detalle nominal autorizado:', { exact: true }).check();
  await page.getByLabel('Confirmo la generación del reporte privado.', { exact: true }).check();
  const pending = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Generar reporte Excel', exact: true }).click();
  expect((await pending).suggestedFilename()).toBe('lectura-documental.xlsx');
});

test('F3-WEB-004 editor forms, audience and rejected-file explanation', async ({ page }) => {
  await login(page, 'manager');
  await visit(page, 'drafts/', 'document-management');
  await visit(page, 'drafts/new/', 'document-create-form');
  await page.evaluate(() => { document.querySelector<HTMLFormElement>('main form')!.noValidate = true; });
  await page.locator('main button[type=submit]').click();
  await expect(page.getByRole('heading', { name: 'Revise el borrador y su audiencia', exact: true })).toBeVisible();
  await inspect(page, 'document-form-errors');
  await visit(page, `drafts/${examples.manual_draft}/edit/`, 'document-edit-audience');
  await visit(page, `drafts/${examples.manual_draft}/audience/`, 'document-audience-preview');
  await visit(page, `drafts/${examples.manual_draft}/upload/`, 'document-upload');
  await visit(page, `drafts/${examples.rejected_draft}/`, 'document-rejected-file');
  await visit(page, '?q=TextoSinteticoSinCoincidencias', 'document-empty-search');
});

test('F3-WEB-005 custodian categories and exceptional restriction', async ({ page }) => {
  await login(page, 'coordinator');
  await visit(page, 'categories/', 'document-categories');
  await visit(page, `categories/${fixture.documents.categories.RULES}/`, 'document-category-policy');
  await visit(page, `${examples.rules_v3}/measure/restrict/`, 'document-restriction-form');
  expect((await page.goto(base + examples.restricted + '/?history=1'))?.status()).toBe(403);
});

test('F3-WEB-007 preview, separate approval and scheduled publication forms', async ({ page }) => {
  await login(page, 'supervisor');
  await visit(page, `drafts/${examples.review_draft}/`, 'document-review-draft');
  const response = page.waitForResponse(r => r.url().endsWith('/preview/') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Consultar general.pdf', exact: true }).click();
  const content = await response;
  expect(content.status()).toBe(200);
  expect(content.headers()['content-type']).toContain('application/pdf');
  await visit(page, `drafts/${examples.review_draft}/actions/approve/`, 'document-approval-form');
  await page.locator('input[type=checkbox]').check();
  await page.getByRole('button', { name: 'Aprobar revisión', exact: true }).click();
  await expect(page.getByText('Aprobado', { exact: true })).toBeVisible();
  await page.context().clearCookies();
  await login(page, 'publisher');
  await visit(page, `drafts/${examples.review_draft}/actions/schedule/`, 'document-schedule-form');
  await visit(page, `drafts/${examples.scheduled}/`, 'document-scheduled');
});

test('F3-WEB-006 technical role has no documentary metadata or counts', async ({ page }) => {
  await login(page, 'admin');
  for (const path of [base, base + examples.rules_v3 + '/', '/api/v1/documents/', '/api/v1/documents/pending/']) {
    expect((await page.goto(path))?.status()).toBe(403);
  }
  await page.goto(base);
  await inspect(page, 'document-technical-denial');
});

test('F3-A11Y-AUTO-001 keyboard, mobile, 320 CSS pixels and enlarged text', async ({ page }) => {
  await login(page, 'owner');
  await page.goto(base);
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Saltar al contenido principal' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.locator('#main')).toBeFocused();
  await page.setViewportSize({ width: 390, height: 844 });
  await inspect(page, 'documents-mobile');
  await page.setViewportSize({ width: 320, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await inspect(page, 'documents-reflow-320');
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await inspect(page, 'documents-text-200');
  await page.emulateMedia({ reducedMotion: 'reduce', forcedColors: 'active' });
  await inspect(page, 'documents-high-contrast');
});
