# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: catalog.spec.ts >> RE-UI-002/003/017 demo works while database stopped
- Location: tests\catalog.spec.ts:78:1

# Error details

```
Error: expect(received).toBe(expected) // Object.is equality

Expected: 503
Received: 200
```

# Test source

```ts
  1  | import { evidenceDirectory } from './evidence';
  2  | import { test, expect } from '@playwright/test';
  3  | import AxeBuilder from '@axe-core/playwright';
  4  | import { mkdirSync, writeFileSync } from 'node:fs';
  5  | import { resolve } from 'node:path';
  6  | 
  7  | const root = evidenceDirectory;
  8  | mkdirSync(resolve(root, 'screenshots'), { recursive: true });
  9  | mkdirSync(resolve(root, 'accessibility'), { recursive: true });
  10 | const viewports = [
  11 |   { name: 'desktop', width: 1440, height: 1000 },
  12 |   { name: 'tablet', width: 768, height: 1024 },
  13 |   { name: 'mobile', width: 390, height: 844 },
  14 | ];
  15 | for (const viewport of viewports) {
  16 |   test(`RE-UI-001/009/010/014/016/019 ${viewport.name}`, async ({ page }) => {
  17 |     await page.setViewportSize(viewport);
  18 |     await page.goto('/demo/real-estate/');
  19 |     await expect(page.getByRole('heading', { level: 1 })).toHaveText('Catálogo de consultorios');
  20 |     await expect(page.getByRole('status')).toHaveText('250 resultados');
  21 |     expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  22 |     const audit = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  23 |     writeFileSync(resolve(root, `accessibility/axe-catalog-${viewport.name}.json`), JSON.stringify({ violations: audit.violations, incomplete: audit.incomplete.map(item => ({ id: item.id, description: item.description })), passes: audit.passes.map(item => item.id) }, null, 2));
  24 |     expect(audit.violations).toEqual([]);
  25 |     if (viewport.name !== 'desktop') await page.setViewportSize({ width: viewport.width, height: viewport.name === 'mobile' ? 1600 : 1400 });
  26 |     await page.screenshot({ path: resolve(root, `screenshots/catalog-${viewport.name}.png`), fullPage: false });
  27 |   });
  28 | }
  29 | 
  30 | test('RE-UI-005/006/007/008/012 filters and empty result', async ({ page }) => {
  31 |   await page.goto('/demo/real-estate/');
  32 |   await page.getByLabel('Identificador o descripción').fill('N908');
  33 |   await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  34 |   await expect(page.getByRole('status')).toHaveText('1 resultado');
  35 |   await expect(page.getByRole('heading', { name: 'N908' })).toBeVisible();
  36 |   await page.screenshot({ path: resolve(root, 'screenshots/catalog-filtered.png'), fullPage: true });
  37 |   await page.getByLabel('Identificador o descripción').fill('Thanos');
  38 |   await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  39 |   await expect(page.getByRole('status')).toHaveText('1 resultado');
  40 |   await page.getByRole('link', { name: 'Limpiar filtros' }).click();
  41 |   await page.getByLabel('Piso', { exact: true }).selectOption('10');
  42 |   await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  43 |   await expect(page.getByText('El piso 10 está inactivo.', { exact: false })).toBeVisible();
  44 |   await page.screenshot({ path: resolve(root, 'screenshots/catalog-inactive-floor.png'), fullPage: true });
  45 |   await page.getByLabel('Disponibilidad').selectOption('ancestor');
  46 |   await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  47 |   await expect(page.locator('.office-grid article')).toHaveCount(18);
  48 |   await page.getByLabel('Identificador o descripción').fill('sin-coincidencias');
  49 |   await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  50 |   await expect(page.getByRole('heading', { name: 'No encontramos espacios' })).toBeVisible();
  51 |   await page.screenshot({ path: resolve(root, 'screenshots/catalog-empty-results.png'), fullPage: true });
  52 | });
  53 | 
  54 | test('RE-UI-013/015 keyboard and text at 200%', async ({ page }) => {
  55 |   await page.setViewportSize({ width: 320, height: 800 });
  56 |   await page.emulateMedia({ reducedMotion: 'reduce' });
  57 |   await page.goto('/demo/real-estate/');
  58 |   await page.keyboard.press('Tab');
  59 |   await expect(page.getByRole('link', { name: 'Saltar al contenido' })).toBeFocused();
  60 |   await expect(page.getByRole('link', { name: 'Saltar al contenido' })).toHaveCSS('outline-style', 'solid');
  61 |   await page.keyboard.press('Enter');
  62 |   await expect(page.getByRole('main')).toBeFocused();
  63 |   await page.keyboard.press('Tab');
  64 |   await expect(page.getByLabel('Identificador o descripción')).toBeFocused();
  65 |   await page.keyboard.press('Tab');
  66 |   await expect(page.getByLabel('Piso', { exact: true })).toBeFocused();
  67 |   await page.keyboard.press('Tab');
  68 |   await expect(page.getByLabel('Disponibilidad')).toBeFocused();
  69 |   await page.keyboard.press('Tab');
  70 |   await expect(page.getByRole('button', { name: 'Buscar', exact: true })).toBeFocused();
  71 |   await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
  72 |   expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  73 |   await page.setViewportSize({ width: 768, height: 1400 });
  74 |   await page.evaluate(() => window.scrollTo(0, 0));
  75 |   await page.screenshot({ path: resolve(root, 'screenshots/catalog-zoom-200.png') });
  76 | });
  77 | 
  78 | test('RE-UI-002/003/017 demo works while database stopped', async ({ page, request }) => {
> 79 |   expect((await request.get('/api/v1/health/ready/')).status()).toBe(503);
     |                                                                 ^ Error: expect(received).toBe(expected) // Object.is equality
  80 |   await page.goto('/demo/real-estate/');
  81 |   await expect(page.getByText('Demostración local', { exact: true })).toBeVisible();
  82 |   await expect(page.locator('input[type=password], input[type=email], form[method=post]')).toHaveCount(0);
  83 |   for (const route of ['institutions', 'campuses', 'buildings', 'floors', 'offices']) {
  84 |     expect((await request.get(`/api/v1/real-estate/${route}/`)).status()).toBe(403);
  85 |   }
  86 | });
  87 | 
```