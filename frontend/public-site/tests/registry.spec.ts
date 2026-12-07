import { test, expect, type Page, type Request } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import { evidenceDirectory } from './evidence';

const reference = JSON.parse(readFileSync(resolve('../..', process.env.ASTRONEXUS_DEMO_REFERENCE ?? '.cache/f13-active-demo.json'), 'utf8'));
const fixture = JSON.parse(readFileSync(resolve(reference.directory, 'browser-registry-fixture.json'), 'utf8'));
const python = resolve('../../.venv/Scripts/python.exe');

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
  const checks: Promise<{ origin: string | undefined; referrer: boolean }>[] = [];
  const observe = (request: Request) => {
    if (request.method() === 'POST') checks.push(request.allHeaders().then(h => ({ origin: h.origin, referrer: !!h.referer })));
  };
  page.on('request', observe);
  await page.goto('/portal/login/');
  await protectedInput(page, 'email', user.email);
  await protectedInput(page, 'password', user.password);
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click();
  if (user.secret) {
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Verificación en dos pasos');
    const code = execFileSync(python, ['-c', 'import sys,pyotp; print(pyotp.TOTP(sys.stdin.read()).now())'], { input: user.secret, encoding: 'utf8' }).trim();
    await protectedInput(page, 'code', code);
    await page.getByRole('button', { name: 'Verificar código', exact: true }).click();
  }
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Bienvenido');
  page.off('request', observe);
  expect(checks.length).toBeGreaterThan(0);
  for (const value of await Promise.all(checks)) expect(value).toEqual({ origin: 'http://127.0.0.1:8001', referrer: false });
}
async function inspect(page: Page, name: string) {
  await page.screenshot({ path: `${evidenceDirectory}/screenshots/${name}.png`, fullPage: true,
    mask: [page.locator('[data-sensitive]'), page.locator('input[type=password]'), page.locator('[name=code]')], maskColor: '#345b60' });
  const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  const violations = result.violations.map(v => ({ id: v.id, impact: v.impact, targets: v.nodes.map(n => n.target) }));
  writeFileSync(`${evidenceDirectory}/accessibility/axe-${name}.json`, JSON.stringify({ violations, passes: result.passes.map(v => v.id), incomplete: result.incomplete.map(v => v.id), human_validation: 'NOT RUN' }, null, 2), { flag: 'wx' });
  expect(violations).toEqual([]);
}
async function visit(page: Page, route: string, name: string) {
  expect((await page.goto('/portal/registry/' + route))?.status()).toBe(200);
  await inspect(page, name);
}
async function confirm(page: Page) {
  await page.getByLabel('Confirmo la operación indicada.', { exact: true }).check();
}

test('F13-REWEB-001 administration, seven templates, integral review and atomic result', async ({ page }) => {
  await login(page, 'admin');
  for (const [route, name] of [
    ['persons/', 'registry-persons'], [`persons/${fixture.registry.person_id}/`, 'person-without-account'],
    ['legal_entities/', 'legal-entities'], ['ownership/', 'office-ownership'],
    [`offices/${fixture.registry.office_id}/`, 'multiple-owners'],
    ['representatives/', 'legal-representation'], ['occupants/', 'office-occupancy'],
    [`offices/${fixture.registry.office_id}/`, 'office-relationships'],
    ['committee/', 'committee-appointments'], ['committee/?q=COM-HIST', 'committee-expired'],
    ['exchange/', 'import-center'], ['exchange/integral/', 'template-downloads'],
  ]) await visit(page, route, name);
  await page.goto('/portal/registry/representatives/?q=REP-001');
  await page.getByRole('row').filter({ has: page.getByRole('cell', { name: 'REP-001', exact: true }) }).getByRole('link', { name: 'Consultar registro e historial', exact: true }).click();
  await page.getByRole('link', { name: /facultades/i }).click();
  await inspect(page, 'representation-capabilities');
  for (const mode of ['offices', 'persons', 'legal_entities', 'ownership', 'representatives', 'occupants', 'integral']) {
    await page.goto('/portal/registry/exchange/' + mode + '/');
    await page.locator('[name=action]').selectOption('template');
    if (['offices', 'integral'].includes(mode)) await page.locator('[name=building_id]').selectOption(fixture.building_id);
    await confirm(page);
    const pending = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Continuar con la operación seleccionada' }).click();
    expect((await pending).suggestedFilename()).toMatch(/^AstroNexus-CMC-.*-v1.xlsx$/);
  }
  for (const variant of ['invalid', 'valid']) {
    await page.goto('/portal/registry/exchange/integral/');
    await page.locator('[name=action]').selectOption('simulate');
    await page.locator('[name=building_id]').selectOption(fixture.building_id);
    await page.locator('input[type=file]').setInputFiles(resolve(reference.directory, `registry-${variant}-v2.xlsx`));
    await confirm(page);
    if (variant === 'valid') await inspect(page, 'integral-import-upload');
    await page.getByRole('button', { name: 'Continuar con la operación seleccionada' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Revisión privada de importación');
    if (variant === 'invalid') {
      await expect(page.getByRole('button', { name: 'Confirmar aplicación atómica' })).toHaveCount(0);
      await inspect(page, 'integral-import-errors');
    } else {
      await inspect(page, 'integral-import-dry-run');
      await page.locator('details').first().locator('summary').click();
      await inspect(page, 'integral-import-differences');
      await confirm(page);
      await page.getByRole('button', { name: 'Confirmar aplicación atómica' }).click();
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Importación aplicada');
      await inspect(page, 'integral-import-result');
    }
  }
});

test('F13-A11Y-001 own offices, private preferences, mobile reflow and revocation by logout', async ({ page }) => {
  await login(page, 'owner');
  await visit(page, 'my-offices/', 'my-offices-desktop');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Saltar al contenido principal' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.locator('#main')).toBeFocused();
  await page.setViewportSize({ width: 320, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await inspect(page, 'my-offices-mobile');
  await page.emulateMedia({ reducedMotion: 'reduce', forcedColors: 'active' });
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.emulateMedia({ forcedColors: 'none' });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await visit(page, 'visibility/', 'directory-preferences');
  const initiallyChecked = await page.getByLabel('Autorizar visibilidad de especialidades:', { exact: true }).isChecked();
  await page.getByLabel('Autorizar visibilidad de especialidades:', { exact: true }).setChecked(!initiallyChecked);
  await confirm(page);
  await page.locator('main button[type=submit]').click();
  await expect(page.getByText('Preferencias guardadas. Esta fase no publica un directorio.', { exact: true })).toBeVisible();
  await page.reload();
  expect(await page.getByLabel('Autorizar visibilidad de especialidades:', { exact: true }).isChecked()).toBe(!initiallyChecked);
  await page.getByLabel('Autorizar visibilidad de especialidades:', { exact: true }).setChecked(initiallyChecked);
  await confirm(page);
  await page.locator('main button[type=submit]').click();
  await expect(page.getByText('Preferencias guardadas. Esta fase no publica un directorio.', { exact: true })).toBeVisible();
  expect((await page.goto('/portal/registry/persons/'))?.status()).toBe(403);
  await page.goto('/portal/registry/my-offices/');
  await page.getByRole('button', { name: 'Cerrar sesión', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Acceso al portal privado');
  await page.goto('/portal/registry/my-offices/');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Acceso al portal privado');
});

test('F13-RESAUTH-001 empty own collection does not disclose registry or foreign offices', async ({ page }) => {
  await login(page, 'publisher');
  await visit(page, 'my-offices/', 'my-offices-empty');
  await page.goto('/portal/registry/visibility/');
  expect(await page.locator('input[type=checkbox]:checked').count()).toBe(0);
  expect((await page.goto(`/portal/registry/my-offices/${fixture.registry.office_id}/`))?.status()).toBe(403);
  const response = await page.request.get('/api/v1/registry/my-offices/');
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({ results: [], count: 0 });
});
