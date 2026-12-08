import { test, expect, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { evidenceDirectory } from './evidence';

const reference = JSON.parse(readFileSync(resolve('../..', process.env.ASTRONEXUS_DEMO_REFERENCE ?? '.cache/f2-active-demo.json'), 'utf8'));
const fixture = JSON.parse(readFileSync(resolve(reference.directory, 'browser-ticket-fixture.json'), 'utf8'));
const examples = fixture.tickets.examples;
const screenshots = resolve(evidenceDirectory, 'screenshots');
mkdirSync(screenshots, { recursive: true });

async function protectedInput(page: Page, name: string, value: string) {
  await page.evaluate(({ name, value }) => {
    const input = document.querySelector<HTMLInputElement>(`input[name="${name}"]`);
    if (!input) throw new Error('Protected field unavailable');
    input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true }));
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
  const path = resolve(screenshots, name + '.png');
  const bytes = await page.screenshot({ path, fullPage: true, mask: [page.locator('[data-sensitive]'), page.locator('input[type=password]'), page.locator('[name=code]')], maskColor: '#345b60' });
  const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  const violations = result.violations.map(v => ({ id: v.id, impact: v.impact, targets: v.nodes.map(n => n.target) }));
  writeFileSync(`${evidenceDirectory}/accessibility/axe-${name}.json`, JSON.stringify({ status: violations.length ? 'FAIL' : 'PASS', violations, passes: result.passes.map(v => v.id), incomplete: result.incomplete.map(v => v.id), human_validation: 'NOT RUN' }, null, 2), { flag: 'wx' });
  writeFileSync(`${evidenceDirectory}/screenshots/${name}.json`, JSON.stringify({ path, context: name, viewport: page.viewportSize(), dimensions: await page.evaluate(() => ({ width: document.documentElement.scrollWidth, height: document.documentElement.scrollHeight })), sha256: createHash('sha256').update(bytes).digest('hex'), synthetic_only: true }, null, 2), { flag: 'wx' });
  expect(violations).toEqual([]);
}
async function visit(page: Page, route: string, name: string) {
  expect((await page.goto('/portal/tickets/' + route))?.status()).toBe(200);
  await inspect(page, name);
}
async function confirm(page: Page) {
  await page.getByLabel('Confirmo la operación indicada.', { exact: true }).check();
}

test('F2-WEB-001 requester history, states, evidence and reflow', async ({ page }) => {
  await login(page, 'owner');
  for (const [route, name] of [
    ['', 'my-tickets'], ['new/', 'new-ticket'],
    [`${examples.open}/`, 'open-ticket'], [`${examples.in_progress}/`, 'in-progress'],
    [`${examples.information}/`, 'information-request'], [`${examples.response}/`, 'information-response'],
    [`${examples.in_progress}/actions/upload/`, 'evidence-upload'],
    [`${examples.resolved}/`, 'resolved-ticket'], [`${examples.resolved}/actions/accept/`, 'acceptance-form'],
    [`${examples.resolved}/actions/rebound/`, 'rebound-form'], [`${examples.multiple_cycles}/`, 'r1-r2-cycles'],
    [`${examples.closed_manual}/`, 'manual-closed'], [`${examples.cancelled}/`, 'cancelled-ticket'],
    ['?folio=NO-SYNTHETIC-MATCH', 'empty-results'],
  ]) await visit(page, route, name);
  await page.goto(`/portal/tickets/${examples.in_progress}/`);
  const evidence = await page.request.get(`/portal/tickets/${examples.in_progress}/evidence/${fixture.tickets.attachment_id}/`);
  expect(evidence.status()).toBe(200);
  expect(evidence.headers()['content-disposition']).toContain('attachment');
  expect(await page.getByText('Nota interna sintética de coordinación', { exact: true }).count()).toBe(0);
  await page.goto('/portal/tickets/new/');
  await page.evaluate(() => { document.querySelector<HTMLFormElement>('main form')!.noValidate = true; });
  await page.locator('main button[type=submit]').click();
  await expect(page.getByText('Revise la información', { exact: true })).toBeVisible();
  await inspect(page, 'validation-errors');
  await page.goto('/portal/tickets/');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Saltar al contenido principal' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.locator('#main')).toBeFocused();
  await page.setViewportSize({ width: 390, height: 844 });
  await inspect(page, 'mobile-tickets');
  await page.setViewportSize({ width: 320, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await inspect(page, 'reflow-320');
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.setViewportSize({ width: 1440, height: 1000 });
  await inspect(page, 'text-200');
  await page.emulateMedia({ reducedMotion: 'reduce', forcedColors: 'active' });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
});

test('F2-WEB-002 staff queue and internal note boundary', async ({ page }) => {
  await login(page, 'staff');
  await visit(page, '?view=unassigned', 'unassigned-queue');
  await visit(page, '?view=all', 'area-work-queue');
  await visit(page, `${examples.in_progress}/actions/internal-note/`, 'internal-note-form');
  expect((await page.goto(`/portal/tickets/${examples.in_progress}/actions/resolve/`))?.status()).toBe(403);
});

test('F2-WEB-003 manager assignment and explicit solution', async ({ page }) => {
  await login(page, 'manager');
  await visit(page, `${examples.in_progress}/actions/assign/`, 'assignment-form');
  await visit(page, `${examples.in_progress}/actions/resolve/`, 'resolution-form');
});

test('F2-WEB-004 coordinator transfer, policy and mandates', async ({ page }) => {
  await login(page, 'coordinator');
  await visit(page, `${examples.in_progress}/actions/transfer/`, 'transfer-form');
  await visit(page, 'areas/', 'service-areas');
  await visit(page, 'policy/', 'ticket-policy');
  await visit(page, 'mandates/', 'personal-mandates');
});

test('F2-WEB-005 supervisor counts and scoped Excel', async ({ page }) => {
  await login(page, 'supervisor');
  await visit(page, 'supervision/', 'supervision-dashboard');
  await visit(page, 'export/?has_rebounds=yes', 'export-filters');
  await confirm(page);
  const pending = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Generar Excel privado', exact: true }).click();
  expect((await pending).suggestedFilename()).toMatch(/\.xlsx$/);
  const csrf = await page.locator('input[name=csrfmiddlewaretoken]').first().inputValue();
  const denied = await page.request.post('/api/v1/tickets/export/', { data: { confirm: true, include_internal: true }, headers: { 'X-CSRFToken': csrf, Origin: 'http://127.0.0.1:8001' } });
  expect(denied.status()).toBe(403);
});

test('F2-WEB-006 shared office selector keeps explicit selections across pages', async ({ page }) => {
  await login(page, 'admin');
  expect((await page.goto('/portal/tickets/'))?.status()).toBe(403);
  await page.goto('/portal/registry/representatives/?q=REP-001');
  await page.getByRole('row').filter({ has: page.getByRole('cell', { name: 'REP-001', exact: true }) }).getByRole('link', { name: 'Consultar registro e historial', exact: true }).click();
  await page.getByRole('link', { name: /facultades/i }).click();
  const picker = page.locator('.office-picker');
  const native = page.locator('select[data-office-picker=multiple]');
  expect(await native.locator('option').count()).toBeGreaterThanOrEqual(250);
  const clear = picker.getByRole('button', { name: 'Limpiar selección' });
  if (await clear.isEnabled()) await clear.click();
  await picker.locator('.picker-results input').first().check();
  const selected = await native.evaluate((node: HTMLSelectElement) => [...node.selectedOptions].map(x => x.value));
  await picker.getByRole('button', { name: 'Página siguiente' }).click();
  await picker.locator('.picker-results input').first().check();
  await picker.getByRole('searchbox').fill('NOT-FOUND-SYNTHETIC');
  await expect(picker.getByText('No hay consultorios que coincidan. La selección actual se conserva.')).toBeVisible();
  const final = await native.evaluate((node: HTMLSelectElement) => [...node.selectedOptions].map(x => x.value));
  expect(final.length).toBe(2);
  expect(final).toContain(selected[0]);
  await inspect(page, 'office-selector-preserved');
  await picker.getByRole('searchbox').fill('R-');
  await inspect(page, 'office-selector');
  await page.setViewportSize({ width: 320, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await inspect(page, 'office-selector-320');
  await clear.click();
  expect(await native.evaluate((node: HTMLSelectElement) => node.selectedOptions.length)).toBe(0);
});

test('F2-WEB-007 browser creation and cancellation preserve original description', async ({ page }) => {
  await login(page, 'owner');
  await page.goto('/portal/tickets/new/');
  await page.locator('[name=title]').fill('Escenario de navegador sintético');
  await page.locator('[name=description]').fill('Descripción original del navegador');
  await page.locator('[name=area_id]').selectOption(fixture.tickets.area_id);
  await page.locator('[name=location_kind]').selectOption('GENERAL');
  await page.locator('[name=location_description]').fill('Vestíbulo ficticio');
  await confirm(page);
  await page.locator('main button[type=submit]').click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/^CMC-\d{4}-\d+$/);
  await page.getByRole('link', { name: 'Cancelar ticket', exact: true }).click();
  await page.locator('[name=reason]').fill('Fin de prueba sintética de navegador');
  await confirm(page);
  await page.locator('main button[type=submit]').click();
  await expect(page.getByText('Descripción original del navegador', { exact: true })).toBeVisible();
  expect(await page.getByRole('link', { name: 'Cancelar ticket', exact: true }).count()).toBe(0);
});
