import { evidenceDirectory } from './evidence';
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = evidenceDirectory;
mkdirSync(resolve(root, 'screenshots'), { recursive: true });
mkdirSync(resolve(root, 'accessibility'), { recursive: true });
const viewports = [
  { name: 'desktop', width: 1440, height: 1000 },
  { name: 'tablet', width: 768, height: 1024 },
  { name: 'mobile', width: 390, height: 844 },
];
for (const viewport of viewports) {
  test(`RE-UI-001/009/010/014/016/019 ${viewport.name}`, async ({ page }) => {
    await page.setViewportSize(viewport);
    await page.goto('/demo/real-estate/');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Catálogo de consultorios');
    await expect(page.getByRole('status')).toHaveText('250 resultados');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    const audit = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    writeFileSync(resolve(root, `accessibility/axe-catalog-${viewport.name}.json`), JSON.stringify({ violations: audit.violations, incomplete: audit.incomplete.map(item => ({ id: item.id, description: item.description })), passes: audit.passes.map(item => item.id) }, null, 2));
    expect(audit.violations).toEqual([]);
    if (viewport.name !== 'desktop') await page.setViewportSize({ width: viewport.width, height: viewport.name === 'mobile' ? 1600 : 1400 });
    await page.screenshot({ path: resolve(root, `screenshots/catalog-${viewport.name}.png`), fullPage: false });
  });
}

test('RE-UI-005/006/007/008/012 filters and empty result', async ({ page }) => {
  await page.goto('/demo/real-estate/');
  await page.getByLabel('Identificador o descripción').fill('N908');
  await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  await expect(page.getByRole('status')).toHaveText('1 resultado');
  await expect(page.getByRole('heading', { name: 'N908' })).toBeVisible();
  await page.screenshot({ path: resolve(root, 'screenshots/catalog-filtered.png'), fullPage: true });
  await page.getByLabel('Identificador o descripción').fill('Thanos');
  await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  await expect(page.getByRole('status')).toHaveText('1 resultado');
  await page.getByRole('link', { name: 'Limpiar filtros' }).click();
  await page.getByLabel('Piso', { exact: true }).selectOption('10');
  await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  await expect(page.getByText('El piso 10 está inactivo.', { exact: false })).toBeVisible();
  await page.screenshot({ path: resolve(root, 'screenshots/catalog-inactive-floor.png'), fullPage: true });
  await page.getByLabel('Disponibilidad').selectOption('ancestor');
  await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  await expect(page.locator('.office-grid article')).toHaveCount(18);
  await page.getByLabel('Identificador o descripción').fill('sin-coincidencias');
  await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'No encontramos espacios' })).toBeVisible();
  await page.screenshot({ path: resolve(root, 'screenshots/catalog-empty-results.png'), fullPage: true });
});

test('RE-UI-013/015 keyboard and text at 200%', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/demo/real-estate/');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Saltar al contenido' })).toBeFocused();
  await expect(page.getByRole('link', { name: 'Saltar al contenido' })).toHaveCSS('outline-style', 'solid');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Identificador o descripción')).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Piso', { exact: true })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Disponibilidad')).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Buscar', exact: true })).toBeFocused();
  await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.setViewportSize({ width: 768, height: 1400 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: resolve(root, 'screenshots/catalog-zoom-200.png') });
});

test('RE-UI-002/003/017 demo works while database stopped', async ({ page, request }) => {
  expect((await request.get('/api/v1/health/ready/')).status()).toBe(503);
  await page.goto('/demo/real-estate/');
  await expect(page.getByText('Demostración local', { exact: true })).toBeVisible();
  await expect(page.locator('input[type=password], input[type=email], form[method=post]')).toHaveCount(0);
  for (const route of ['institutions', 'campuses', 'buildings', 'floors', 'offices']) {
    expect((await request.get(`/api/v1/real-estate/${route}/`)).status()).toBe(403);
  }
});
