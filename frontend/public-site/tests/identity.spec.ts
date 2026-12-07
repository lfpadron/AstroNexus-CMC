import { test, expect, type Page, type Request } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import { evidenceDirectory } from './evidence';

const reference = JSON.parse(readFileSync(resolve('../..', process.env.ASTRONEXUS_DEMO_REFERENCE ?? '.cache/f12-active-demo.json'), 'utf8'));
const fixture = JSON.parse(readFileSync(resolve(reference.directory, 'browser-fixture.json'), 'utf8'));
const python = resolve('../../.venv/Scripts/python.exe');

// Protected values travel in memory, never in CLI arguments, traces, assertions or screenshots.
async function protectedInput(page: Page, name: string, value: string) {
  await page.evaluate(({ name, value }) => {
    const input = document.querySelector<HTMLInputElement>(`input[name="${name}"]`);
    if (!input) throw new Error('Protected field unavailable');
    input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true }));
  }, { name, value });
}
function otp(secret: string) {
  return execFileSync(python, ['-c', 'import sys,pyotp; print(pyotp.TOTP(sys.stdin.read()).now())'], { input: secret, encoding: 'utf8' }).trim();
}
async function login(page: Page, key: string) {
  const user = fixture.users[key];
  const privacyChecks: Promise<{ origin: string | undefined; hasReferrer: boolean }>[] = [];
  const observe = (request: Request) => {
    if (request.method() === 'POST') {
      privacyChecks.push(request.allHeaders().then(headers => ({ origin: headers.origin, hasReferrer: Boolean(headers.referer) })));
    }
  };
  page.on('request', observe);
  await page.goto('/portal/login/');
  await protectedInput(page, 'email', user.email);
  await protectedInput(page, 'password', user.password);
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click();
  if (user.secret) {
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Verificación en dos pasos');
    await protectedInput(page, 'code', otp(user.secret));
    await page.getByRole('button', { name: 'Verificar código', exact: true }).click();
  }
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Bienvenido');
  page.off('request', observe);
  expect(privacyChecks.length).toBeGreaterThan(0);
  for (const value of await Promise.all(privacyChecks)) {
    expect(value).toEqual({ origin: 'http://127.0.0.1:8001', hasReferrer: false });
  }
}
async function capture(page: Page, name: string) {
  await page.screenshot({ path: `${evidenceDirectory}/screenshots/${name}.png`, fullPage: true,
    mask: [page.locator('[data-sensitive]'), page.locator('input:not([type="checkbox"]):not([type="radio"])')], maskColor: '#345b60' });
}
async function accessible(page: Page, name: string) {
  const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  const violations = results.violations.map(item => ({ id: item.id, impact: item.impact, targets: item.nodes.map(node => node.target) }));
  writeFileSync(`${evidenceDirectory}/accessibility/axe-${name}.json`, JSON.stringify({ violations, passes: results.passes.map(item => item.id), incomplete: results.incomplete.map(item => item.id), human_validation: 'NOT RUN' }, null, 2), { flag: 'wx' });
  expect(violations).toEqual([]);
}
async function confirm(page: Page) {
  await page.getByLabel('Confirmo la operación indicada.', { exact: true }).check();
}

test('F12-WEB-001 login desktop/mobile, keyboard, password toggle and CSRF', async ({ page }) => {
  await page.goto('/portal/login/');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Saltar al contenido principal' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.locator('#main')).toBeFocused();
  await page.getByRole('button', { name: 'Mostrar contraseña', exact: true }).click();
  await expect(page.locator('[name=password]')).toHaveAttribute('type', 'text');
  await page.getByRole('button', { name: 'Ocultar contraseña', exact: true }).click();
  await capture(page, 'login-desktop');
  await accessible(page, 'login-desktop');
  await page.setViewportSize({ width: 320, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await capture(page, 'login-mobile');
  await accessible(page, 'login-mobile');
  const response = await page.request.post('/portal/login/', { form: { email: 'synthetic@example.test', password: 'invalid' } });
  expect(response.status()).toBe(403);
});

test('F12-WEB-002 activation, policy errors, MFA setup/challenge and protected mobile profile', async ({ page }) => {
  await page.goto('/portal/activate/');
  await capture(page, 'activation');
  await protectedInput(page, 'token', fixture.users.activation.token);
  await page.getByLabel(/^Nombre:/).fill('Persona');
  await page.getByLabel(/^Apellidos:/).fill('Sintética de navegador');
  await page.getByLabel(/^Teléfono principal:/).fill('5550000000');
  await protectedInput(page, 'password', 'short');
  await confirm(page);
  await page.getByRole('button', { name: 'Activar cuenta', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Revise la información' })).toBeVisible();
  await expect(page.locator('.error-summary')).toBeFocused();
  await capture(page, 'password-validation');
  await accessible(page, 'password-validation');
  await protectedInput(page, 'token', fixture.users.activation.token);
  await protectedInput(page, 'password', fixture.users.activation.password);
  await page.getByRole('button', { name: 'Activar cuenta', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Cuenta activada');
  await login(page, 'activation');
  await page.goto('/portal/mfa/setup/');
  await capture(page, 'mfa-setup');
  await accessible(page, 'mfa-setup');
  const secret = (await page.locator('.secret').textContent())!.trim();
  await protectedInput(page, 'code', otp(secret));
  await confirm(page);
  await page.getByRole('button', { name: 'Confirmar MFA', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('MFA configurado');
  await page.getByRole('button', { name: 'Cerrar sesión', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Acceso al portal privado');
  await page.goto('/portal/login/');
  await protectedInput(page, 'email', fixture.users.activation.email);
  await protectedInput(page, 'password', fixture.users.activation.password);
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click();
  await capture(page, 'mfa-challenge');
  await accessible(page, 'mfa-challenge');
  // Use the next accepted TOTP window; no replay of the enrollment code.
  const next = execFileSync(python, ['-c', 'import sys,time,pyotp; print(pyotp.TOTP(sys.stdin.read()).at(time.time()+30))'], { input: secret, encoding: 'utf8' }).trim();
  await protectedInput(page, 'code', next);
  await page.getByRole('button', { name: 'Verificar código', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Bienvenido');
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto('/portal/profile/');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await capture(page, 'profile-mobile');
  await accessible(page, 'profile-mobile');
  const denied = await page.goto('/portal/admin/users/');
  expect(denied?.status()).toBe(403);
});

test('F12-WEB-003 administrative screens, temporal conflict and Excel review/apply/export', async ({ page }) => {
  await login(page, 'admin');
  const screens = [
    ['', 'private-home'], ['admin/users/', 'users-list'], ['admin/invitations/', 'invitations'],
    ['admin/roles/', 'roles'], ['admin/administrators/', 'administrators'],
    ['admin/administrators/duties/', 'administrator-duty-calendar'], ['admin/companies/', 'companies'],
    ['admin/service-areas/', 'service-areas'], ['admin/real-estate/', 'real-estate-admin'],
  ];
  for (const [route, name] of screens) {
    const response = await page.goto('/portal/' + route);
    expect(response?.status()).toBe(200);
    await capture(page, name);
    await accessible(page, name);
  }
  await page.goto('/portal/admin/administrators/duties/');
  await page.locator('[name=appointment_id]').selectOption(fixture.users.reserve.appointment_id);
  await page.getByLabel(/^Motivo:/).fill('Conflicto sintético de capacidad');
  await confirm(page);
  await page.getByRole('button', { name: 'Programar habilitación', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Revise la información' })).toBeVisible();
  await capture(page, 'administrator-duty-conflict');
  await accessible(page, 'administrator-duty-conflict');
  for (const name of ['invalid', 'valid']) {
    await page.goto(`/portal/admin/real-estate/building/${fixture.building_id}/import/`);
    await page.locator('input[type=file]').setInputFiles(resolve(reference.directory, `${name}.xlsx`));
    await confirm(page);
    await page.getByRole('button', { name: 'Validar y generar dry-run', exact: true }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Revisión de importación Excel');
    if (name === 'invalid') {
      await expect(page.getByRole('button', { name: 'Aplicar exactamente esta revisión' })).toHaveCount(0);
      await capture(page, 'excel-validation-errors');
      await accessible(page, 'excel-validation-errors');
    } else {
      await capture(page, 'excel-dry-run');
      await page.getByRole('heading', { name: 'Diferencias legibles por fila' }).scrollIntoViewIfNeeded();
      await capture(page, 'excel-differences');
      await accessible(page, 'excel-differences');
      await confirm(page);
      await page.getByRole('button', { name: 'Aplicar exactamente esta revisión', exact: true }).click();
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Importación aplicada');
    }
  }
  await page.goto(`/portal/admin/real-estate/building/${fixture.building_id}/export/`);
  await confirm(page);
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Generar descarga', exact: true }).click();
  expect((await download).suggestedFilename()).toBe('consultorios.xlsx');
});

test('F12-WEB-004 ordinary scopes, zoom, reduced motion and server logout', async ({ page }) => {
  await login(page, 'owner');
  const denied = await page.goto('/portal/admin/real-estate/');
  expect(denied?.status()).toBe(403);
  await page.goto('/portal/profile/');
  await page.emulateMedia({ reducedMotion: 'reduce', forcedColors: 'active' });
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await capture(page, 'profile-zoom-200');
  await page.getByRole('button', { name: 'Cerrar sesión', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Acceso al portal privado');
  await page.goto('/portal/profile/');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Acceso al portal privado');
});
