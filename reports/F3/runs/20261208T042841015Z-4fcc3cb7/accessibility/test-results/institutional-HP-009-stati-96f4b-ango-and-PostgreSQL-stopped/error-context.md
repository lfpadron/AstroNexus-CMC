# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: institutional.spec.ts >> HP-009 static portal with Django and PostgreSQL stopped
- Location: tests\institutional.spec.ts:109:1

# Error details

```
Error: expect(received).toBe(expected) // Object.is equality

Expected: false
Received: true
```

# Test source

```ts
  19  |   test(`HP-A11Y-001/002/003/007/009/014: ${route.name}`, async ({ page }) => {
  20  |     const response = await page.goto(route.path);
  21  |     expect(response?.status()).toBe(route.status);
  22  |     await expect(page.getByRole('heading', { level: 1 })).toHaveText(route.title);
  23  |     await expect(page.locator('html')).toHaveAttribute('lang', 'es-MX');
  24  |     await expect(page.getByRole('main')).toHaveCount(1);
  25  |     await expect(page.getByRole('navigation', { name: 'Navegación principal' })).toHaveCount(1);
  26  |     await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex, nofollow');
  27  |     await expect(page).toHaveTitle(/Demostración/);
  28  |     const audit = await new AxeBuilder({ page }).analyze();
  29  |     writeFileSync(resolve(output, `accessibility/axe-${route.name}.json`), JSON.stringify({ url: route.path, violations: audit.violations, incomplete: audit.incomplete.map(item => ({ id: item.id, description: item.description })), passes: audit.passes.map(item => item.id) }, null, 2));
  30  |     expect(audit.violations).toEqual([]);
  31  |     if (route.name === 'privacy' || route.name === 'not-found') await page.screenshot({ path: resolve(output, `screenshots/${route.name === 'privacy' ? 'privacy-desktop' : 'not-found'}.png`), fullPage: true });
  32  |   });
  33  | }
  34  | 
  35  | const viewports = [
  36  |   { width: 320, height: 568, name: 'mobile-small' }, { width: 375, height: 812, name: 'mobile-375' },
  37  |   { width: 390, height: 844, name: 'mobile' }, { width: 768, height: 1024, name: 'tablet' },
  38  |   { width: 1366, height: 768, name: 'laptop' }, { width: 1920, height: 1080, name: 'desktop' },
  39  | ];
  40  | for (const viewport of viewports) {
  41  |   test(`HP-008/023 responsive ${viewport.width}x${viewport.height}`, async ({ page }) => {
  42  |     await page.setViewportSize(viewport); await page.goto('/');
  43  |     expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  44  |     await expect(page.getByRole('link', { name: 'Médicos y propietarios', exact: true })).toBeVisible();
  45  |     const controls = await page.locator('a, summary').evaluateAll(elements => elements.filter(element => !element.classList.contains('skip-link')).map(element => { const box = element.getBoundingClientRect(); return { width: box.width, height: box.height }; }));
  46  |     expect(controls.every(box => box.width >= 44 && box.height >= 44)).toBeTruthy();
  47  |     await page.screenshot({ path: resolve(output, `screenshots/home-${viewport.name}.png`), fullPage: true });
  48  |   });
  49  | }
  50  | 
  51  | test('HP-005/006 access routes work without requesting credentials', async ({ page }) => {
  52  |   await page.goto('/'); await page.getByRole('link', { name: 'Médicos y propietarios', exact: true }).click();
  53  |   await expect(page).toHaveURL(/\/acceso\/$/); await expect(page.locator('form, input, textarea')).toHaveCount(0);
  54  |   await page.getByRole('link', { name: 'Volver al inicio', exact: true }).click();
  55  |   await page.getByRole('link', { name: 'Acceso administrativo', exact: true }).click();
  56  |   await expect(page).toHaveURL(/\/acceso\/$/);
  57  |   await page.setViewportSize({ width: 390, height: 844 });
  58  |   await page.screenshot({ path: resolve(output, 'screenshots/access-mobile.png'), fullPage: true });
  59  | });
  60  | 
  61  | test('HP-019/021/022 no external requests, tracking, data capture or fake contacts', async ({ page, context }) => {
  62  |   const external: string[] = [];
  63  |   page.on('request', request => { if (!request.url().startsWith('http://127.0.0.1:4321/')) external.push(request.url()); });
  64  |   for (const route of routes) {
  65  |     await page.goto(route.path); await expect(page.locator('form, input, textarea, iframe, video, audio')).toHaveCount(0);
  66  |     await expect(page.locator('a[href=""], a[href="#"], a[href^="mailto:"], a[href^="tel:"]')).toHaveCount(0);
  67  |     await expect(page.locator('script[src], link[href^="https:"], img[src^="https:"]')).toHaveCount(0);
  68  |   }
  69  |   expect(external).toEqual([]); expect(await context.cookies()).toEqual([]);
  70  |   expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
  71  |   const robots = await page.request.get('/robots.txt'); expect(await robots.text()).toContain('Disallow: /');
  72  | });
  73  | 
  74  | test('HP-A11Y-004/005/006/016 keyboard reaches all controls without traps', async ({ page }) => {
  75  |   await page.goto('/'); await page.keyboard.press('Tab');
  76  |   await expect(page.getByRole('link', { name: 'Saltar al contenido' })).toBeFocused();
  77  |   await page.keyboard.press('Enter'); await expect(page.getByRole('main')).toBeFocused();
  78  |   for (const name of ['Médicos y propietarios', 'Acceso administrativo']) {
  79  |     await page.keyboard.press('Tab'); await expect(page.getByRole('link', { name, exact: true })).toBeFocused();
  80  |     expect(await page.locator(':focus').evaluate(element => getComputedStyle(element).outlineWidth)).toBe('3px');
  81  |   }
  82  |   await page.keyboard.press('Tab'); await expect(page.locator('summary')).toBeFocused();
  83  |   await page.keyboard.press('Enter'); await expect(page.locator('details')).toHaveAttribute('open', '');
  84  |   expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  85  |   await page.keyboard.press('Tab'); await expect(page.getByRole('link', { name: 'Aviso de privacidad', exact: true })).toBeFocused();
  86  |   await page.keyboard.press('Shift+Tab'); await expect(page.locator('summary')).toBeFocused();
  87  | });
  88  | 
  89  | test('HP-A11Y-010/011/013/015 orientation, enlarged text and reduced motion', async ({ page }) => {
  90  |   await page.emulateMedia({ reducedMotion: 'reduce' });
  91  |   for (const route of routes) {
  92  |     await page.setViewportSize({ width: 320, height: 568 }); await page.goto(route.path);
  93  |     await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
  94  |     expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  95  |     if (route.name === 'home') await page.screenshot({ path: resolve(output, 'screenshots/home-zoom-200.png'), fullPage: true });
  96  |     await page.setViewportSize({ width: 844, height: 390 });
  97  |     expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  98  |     expect(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches)).toBeTruthy();
  99  |   }
  100 | });
  101 | 
  102 | test('HP-A11Y high contrast retains content and visible controls', async ({ page }) => {
  103 |   await page.emulateMedia({ forcedColors: 'active' }); await page.goto('/');
  104 |   await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  105 |   await expect(page.getByRole('link', { name: 'Médicos y propietarios', exact: true })).toBeVisible();
  106 |   await page.screenshot({ path: resolve(output, 'screenshots/home-high-contrast.png'), fullPage: true });
  107 | });
  108 | 
  109 | test('HP-009 static portal with Django and PostgreSQL stopped', async ({ page }) => {
  110 |   async function open(port: number): Promise<boolean> {
  111 |     return new Promise(resolve => {
  112 |       const socket = createConnection({ port, host: '127.0.0.1' });
  113 |       socket.setTimeout(1000);
  114 |       socket.on('connect', () => { socket.destroy(); resolve(true); });
  115 |       socket.on('error', () => resolve(false));
  116 |       socket.on('timeout', () => { socket.destroy(); resolve(false); });
  117 |     });
  118 |   }
> 119 |   expect(await open(8000)).toBe(false); expect(await open(55432)).toBe(false);
      |                                                                   ^ Error: expect(received).toBe(expected) // Object.is equality
  120 |   await page.goto('/'); await expect(page.getByRole('heading', { level: 1 })).toHaveText('Capital Medical Center');
  121 | });
  122 | 
  123 | test('HP performance: local laboratory LCP and CLS, no field INP claim', async ({ page }) => {
  124 |   await page.addInitScript(() => {
  125 |     const metrics = { lcp: 0, cls: 0 };
  126 |     Object.assign(window, { __lab: metrics });
  127 |     new PerformanceObserver(list => { for (const entry of list.getEntries()) metrics.lcp = entry.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
  128 |     new PerformanceObserver(list => { for (const entry of list.getEntries() as any[]) if (!entry.hadRecentInput) metrics.cls += entry.value; }).observe({ type: 'layout-shift', buffered: true });
  129 |   });
  130 |   await page.goto('/'); await page.waitForFunction(() => (window as any).__lab.lcp > 0);
  131 |   const metrics = await page.evaluate(() => ({ ...(window as any).__lab, resources: performance.getEntriesByType('resource').length }));
  132 |   writeFileSync(resolve(output, 'performance.json'), JSON.stringify({ kind: 'single_local_laboratory_sample', ...metrics, lcp_unit: 'milliseconds', inp: null, field_data: false, throttling: 'none', viewport: page.viewportSize() }, null, 2));
  133 |   expect(metrics.lcp).toBeGreaterThan(0);
  134 | });
  135 | 
```