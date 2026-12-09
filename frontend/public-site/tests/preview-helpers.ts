import { expect, type Page, type BrowserContext } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { evidenceDirectory } from './evidence';
export const reference = JSON.parse(readFileSync(resolve('../../.cache/preview/active.json'), 'utf8'));
export const fixture = JSON.parse(readFileSync(resolve(reference.directory, 'browser-document-fixture.json'), 'utf8'));
const authenticatedCookies = new Map<string, Awaited<ReturnType<BrowserContext['cookies']>>>();
export async function protectedInput(page: Page, name: string, value: string) {
  await page.evaluate(({ name, value }) => {
    const field = document.querySelector<HTMLInputElement>(`input[name="${name}"]`);
    if (!field) throw new Error('Protected input unavailable');
    field.value = value; field.dispatchEvent(new Event('input', { bubbles: true }));
  }, { name, value });
}
export async function login(page: Page, key: string) {
  const previous = authenticatedCookies.get(key);
  if (previous) {
    await page.context().addCookies(previous);
    await page.goto('/portal/');
    if ((await page.getByRole('heading', {level:1}).innerText()).includes('Bienvenido')) return;
  }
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
  authenticatedCookies.set(key, await page.context().cookies());
}
export async function inspect(page: Page, name: string, runAxe = true) {
  const file = `${evidenceDirectory}/screenshots/preview-${name}.png`;
  const bytes = await page.screenshot({ path: file, fullPage: true,
    mask: [page.locator('[data-sensitive]'), page.locator('input[type=password]'), page.locator('[name=code]'), page.locator('[name=token]'), page.locator('.secret')], maskColor: '#345b60' });
  const result = runAxe ? await new AxeBuilder({ page }).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze() : undefined;
  const violations = result?.violations.map(v => ({ id: v.id, impact: v.impact, targets: v.nodes.map(n => n.target) })) ?? [];
  writeFileSync(`${evidenceDirectory}/accessibility/axe-preview-${name}.json`, JSON.stringify({status: runAxe ? (violations.length ? 'FAIL' : 'PASS') : 'NOT RUN', reason:runAxe ? undefined : 'JavaScript disabled; native workflow checked separately', violations, human_validation: 'NOT RUN'}, null, 2), {flag:'wx'});
  writeFileSync(`${evidenceDirectory}/screenshots/preview-${name}.json`, JSON.stringify({path:file, context:name, viewport:page.viewportSize(), sha256:createHash('sha256').update(bytes).digest('hex'), synthetic_only:true}, null,2), {flag:'wx'});
  expect(violations).toEqual([]);
}
export async function submit(page: Page) {
  const check = page.locator('main input[name=confirm]');
  if (await check.count()) await check.check();
  await page.locator('main button[type=submit]').last().click();
}
export async function action(page: Page, ticket: string, action: string, fields: Record<string,string> = {}) {
  expect((await page.goto(`${ticket}actions/${action}/`))?.status()).toBe(200);
  for (const [name, value] of Object.entries(fields)) await page.locator(`[name=${name}]`).fill(value);
  await submit(page);
  await expect(page).toHaveURL(new RegExp(ticket.replaceAll('/', '\\/')+'$'));
}
export function record(name: string, data: unknown) {
  writeFileSync(`${evidenceDirectory}/${name}.json`, JSON.stringify(data, null, 2), { flag: 'wx' });
}
