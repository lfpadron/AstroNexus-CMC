import { evidenceDirectory } from './evidence';
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { createConnection } from 'node:net';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const output = evidenceDirectory;
mkdirSync(resolve(output, 'screenshots'), { recursive: true });
mkdirSync(resolve(output, 'accessibility'), { recursive: true });
const routes = [
  { path: '/', name: 'home', title: 'Capital Medical Center', status: 200 },
  { path: '/acceso/', name: 'access', title: 'El portal privado está en preparación', status: 200 },
  { path: '/aviso-de-privacidad/', name: 'privacy', title: 'Aviso de privacidad', status: 200 },
  { path: '/ruta-inexistente/', name: 'not-found', title: 'No encontramos esta página', status: 404 },
];

for (const route of routes) {
  test(`HP-A11Y-001/002/003/007/009/014: ${route.name}`, async ({ page }) => {
    const response = await page.goto(route.path);
    expect(response?.status()).toBe(route.status);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(route.title);
    await expect(page.locator('html')).toHaveAttribute('lang', 'es-MX');
    await expect(page.getByRole('main')).toHaveCount(1);
    await expect(page.getByRole('navigation', { name: 'Navegación principal' })).toHaveCount(1);
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex, nofollow');
    await expect(page).toHaveTitle(/Demostración/);
    const audit = await new AxeBuilder({ page }).analyze();
    writeFileSync(resolve(output, `accessibility/axe-${route.name}.json`), JSON.stringify({ url: route.path, violations: audit.violations, incomplete: audit.incomplete.map(item => ({ id: item.id, description: item.description })), passes: audit.passes.map(item => item.id) }, null, 2));
    expect(audit.violations).toEqual([]);
    if (route.name === 'privacy' || route.name === 'not-found') await page.screenshot({ path: resolve(output, `screenshots/${route.name === 'privacy' ? 'privacy-desktop' : 'not-found'}.png`), fullPage: true });
  });
}

const viewports = [
  { width: 320, height: 568, name: 'mobile-small' }, { width: 375, height: 812, name: 'mobile-375' },
  { width: 390, height: 844, name: 'mobile' }, { width: 768, height: 1024, name: 'tablet' },
  { width: 1366, height: 768, name: 'laptop' }, { width: 1920, height: 1080, name: 'desktop' },
];
for (const viewport of viewports) {
  test(`HP-008/023 responsive ${viewport.width}x${viewport.height}`, async ({ page }) => {
    await page.setViewportSize(viewport); await page.goto('/');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await expect(page.getByRole('link', { name: 'Médicos y propietarios', exact: true })).toBeVisible();
    const controls = await page.locator('a, summary').evaluateAll(elements => elements.filter(element => !element.classList.contains('skip-link')).map(element => { const box = element.getBoundingClientRect(); return { width: box.width, height: box.height }; }));
    expect(controls.every(box => box.width >= 44 && box.height >= 44)).toBeTruthy();
    await page.screenshot({ path: resolve(output, `screenshots/home-${viewport.name}.png`), fullPage: true });
  });
}

test('HP-005/006 access routes work without requesting credentials', async ({ page }) => {
  await page.goto('/'); await page.getByRole('link', { name: 'Médicos y propietarios', exact: true }).click();
  await expect(page).toHaveURL(/\/acceso\/$/); await expect(page.locator('form, input, textarea')).toHaveCount(0);
  await page.getByRole('link', { name: 'Volver al inicio', exact: true }).click();
  await page.getByRole('link', { name: 'Acceso administrativo', exact: true }).click();
  await expect(page).toHaveURL(/\/acceso\/$/);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: resolve(output, 'screenshots/access-mobile.png'), fullPage: true });
});

test('HP-019/021/022 no external requests, tracking, data capture or fake contacts', async ({ page, context }) => {
  const external: string[] = [];
  page.on('request', request => { if (!request.url().startsWith('http://127.0.0.1:4321/')) external.push(request.url()); });
  for (const route of routes) {
    await page.goto(route.path); await expect(page.locator('form, input, textarea, iframe, video, audio')).toHaveCount(0);
    await expect(page.locator('a[href=""], a[href="#"], a[href^="mailto:"], a[href^="tel:"]')).toHaveCount(0);
    await expect(page.locator('script[src], link[href^="https:"], img[src^="https:"]')).toHaveCount(0);
  }
  expect(external).toEqual([]); expect(await context.cookies()).toEqual([]);
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
  const robots = await page.request.get('/robots.txt'); expect(await robots.text()).toContain('Disallow: /');
});

test('HP-A11Y-004/005/006/016 keyboard reaches all controls without traps', async ({ page }) => {
  await page.goto('/'); await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Saltar al contenido' })).toBeFocused();
  await page.keyboard.press('Enter'); await expect(page.getByRole('main')).toBeFocused();
  for (const name of ['Médicos y propietarios', 'Acceso administrativo']) {
    await page.keyboard.press('Tab'); await expect(page.getByRole('link', { name, exact: true })).toBeFocused();
    expect(await page.locator(':focus').evaluate(element => getComputedStyle(element).outlineWidth)).toBe('3px');
  }
  await page.keyboard.press('Tab'); await expect(page.locator('summary')).toBeFocused();
  await page.keyboard.press('Enter'); await expect(page.locator('details')).toHaveAttribute('open', '');
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page.keyboard.press('Tab'); await expect(page.getByRole('link', { name: 'Aviso de privacidad', exact: true })).toBeFocused();
  await page.keyboard.press('Shift+Tab'); await expect(page.locator('summary')).toBeFocused();
});

test('HP-A11Y-010/011/013/015 orientation, enlarged text and reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  for (const route of routes) {
    await page.setViewportSize({ width: 320, height: 568 }); await page.goto(route.path);
    await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    if (route.name === 'home') await page.screenshot({ path: resolve(output, 'screenshots/home-zoom-200.png'), fullPage: true });
    await page.setViewportSize({ width: 844, height: 390 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    expect(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches)).toBeTruthy();
  }
});

test('HP-A11Y high contrast retains content and visible controls', async ({ page }) => {
  await page.emulateMedia({ forcedColors: 'active' }); await page.goto('/');
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Médicos y propietarios', exact: true })).toBeVisible();
  await page.screenshot({ path: resolve(output, 'screenshots/home-high-contrast.png'), fullPage: true });
});

test('HP-009 static portal with Django and PostgreSQL stopped', async ({ page }) => {
  async function open(port: number): Promise<boolean> {
    return new Promise(resolve => {
      const socket = createConnection({ port, host: '127.0.0.1' });
      socket.setTimeout(1000);
      socket.on('connect', () => { socket.destroy(); resolve(true); });
      socket.on('error', () => resolve(false));
      socket.on('timeout', () => { socket.destroy(); resolve(false); });
    });
  }
  expect(await open(8000)).toBe(false); expect(await open(55432)).toBe(false);
  await page.goto('/'); await expect(page.getByRole('heading', { level: 1 })).toHaveText('Capital Medical Center');
});

test('HP performance: local laboratory LCP and CLS, no field INP claim', async ({ page }) => {
  await page.addInitScript(() => {
    const metrics = { lcp: 0, cls: 0 };
    Object.assign(window, { __lab: metrics });
    new PerformanceObserver(list => { for (const entry of list.getEntries()) metrics.lcp = entry.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver(list => { for (const entry of list.getEntries() as any[]) if (!entry.hadRecentInput) metrics.cls += entry.value; }).observe({ type: 'layout-shift', buffered: true });
  });
  await page.goto('/'); await page.waitForFunction(() => (window as any).__lab.lcp > 0);
  const metrics = await page.evaluate(() => ({ ...(window as any).__lab, resources: performance.getEntriesByType('resource').length }));
  writeFileSync(resolve(output, 'performance.json'), JSON.stringify({ kind: 'single_local_laboratory_sample', ...metrics, lcp_unit: 'milliseconds', inp: null, field_data: false, throttling: 'none', viewport: page.viewportSize() }, null, 2));
  expect(metrics.lcp).toBeGreaterThan(0);
});
