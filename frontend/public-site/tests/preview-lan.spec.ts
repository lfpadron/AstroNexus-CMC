import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { reference, login, inspect } from './preview-helpers';

test('F31-NET-E2E-001 LAN HTTP login, same-origin navigation, mobile and logout', async ({ browser }) => {
  const settings = JSON.parse(readFileSync(resolve('../../.cache/preview/lan.json'), 'utf8'));
  test.skip(settings.mode !== 'http-test', 'Requires explicitly enabled LAN HTTP test mode');
  const origin = `http://${settings.address}:${new URL(reference.origin).port}`;
  const context = await browser.newContext({ baseURL: origin, viewport: { width: 390, height: 844 } });
  const page = await context.newPage();
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.name));
  try {
    expect((await page.goto('/'))?.status()).toBe(200);
    await inspect(page, 'network-public-mobile');
    for (let index = 0; index < 2; index++) {
      await page.goto('/');
      await page.locator('a[href="/portal/login/"]').nth(index).click();
      await expect(page).toHaveURL(origin + '/portal/login/');
    }
    await inspect(page, 'network-login-mobile');
    await login(page, 'doctor');
    await expect(page).toHaveURL(origin + '/portal/');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await inspect(page, 'network-doctor-mobile');
    await page.getByRole('button', { name: 'Cerrar sesión', exact: true }).click();
    await expect(page).toHaveURL(origin + '/');
    expect(errors).toEqual([]);
  } finally {
    await context.close();
  }
});
