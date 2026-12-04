# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: institutional.spec.ts >> HP-A11Y-004/005/006/016 keyboard reaches all controls without traps
- Location: tests\institutional.spec.ts:73:1

# Error details

```
Error: expect(received).toEqual(expected) // deep equality

- Expected  -  1
+ Received  + 77

- Array []
+ Array [
+   Object {
+     "description": "Ensure that elements labelled through their content must have their visible text as part of their accessible name",
+     "help": "Elements must have their visible text as part of their accessible name",
+     "helpUrl": "https://dequeuniversity.com/rules/axe/4.14/label-content-name-mismatch?application=playwright",
+     "id": "label-content-name-mismatch",
+     "impact": "serious",
+     "nodes": Array [
+       Object {
+         "all": Array [],
+         "any": Array [
+           Object {
+             "data": null,
+             "id": "label-content-name-mismatch",
+             "impact": "serious",
+             "message": "Text inside the element is not included in the accessible name",
+             "relatedNodes": Array [],
+           },
+         ],
+         "failureSummary": "Fix any of the following:
+   Text inside the element is not included in the accessible name",
+         "html": "<a class=\"institution-lockup\" href=\"/\" aria-label=\"Capital Medical Center, inicio\"><span class=\"logo-placeholder\" aria-hidden=\"true\">CMC</span><span class=\"institution-name\">Capital Medical Center<small>Identidad gráfica provisional</small></span></a>",
+         "impact": "serious",
+         "none": Array [],
+         "target": Array [
+           ".institution-lockup",
+         ],
+       },
+     ],
+     "tags": Array [
+       "cat.semantics",
+       "wcag21a",
+       "wcag253",
+       "EN-301-549",
+       "EN-9.2.5.3",
+       "RGAAv4",
+       "RGAA-6.1.5",
+     ],
+   },
+   Object {
+     "description": "Ensure all page content is contained by landmarks",
+     "help": "All page content should be contained by landmarks",
+     "helpUrl": "https://dequeuniversity.com/rules/axe/4.14/region?application=playwright",
+     "id": "region",
+     "impact": "moderate",
+     "nodes": Array [
+       Object {
+         "all": Array [],
+         "any": Array [
+           Object {
+             "data": Object {
+               "isIframe": false,
+             },
+             "id": "region",
+             "impact": "moderate",
+             "message": "Some page content is not contained by landmarks",
+             "relatedNodes": Array [],
+           },
+         ],
+         "failureSummary": "Fix any of the following:
+   Some page content is not contained by landmarks",
+         "html": "<div class=\"demo-banner\"><div class=\"wrapper\"><strong>Demostración local</strong><span>Contenido e identidad provisionales. Sitio sin autorización de publicación.</span></div></div>",
+         "impact": "moderate",
+         "none": Array [],
+         "target": Array [
+           ".demo-banner",
+         ],
+       },
+     ],
+     "tags": Array [
+       "cat.keyboard",
+       "best-practice",
+       "RGAAv4",
+       "RGAA-9.2.1",
+     ],
+   },
+ ]
```

# Page snapshot

```yaml
- generic [ref=e1]:
  - link "Saltar al contenido" [ref=e2] [cursor=pointer]:
    - /url: "#main"
  - generic [ref=e4]:
    - strong [ref=e5]: Demostración local
    - generic [ref=e6]: Contenido e identidad provisionales. Sitio sin autorización de publicación.
  - banner [ref=e7]:
    - link "Capital Medical Center, inicio" [ref=e8] [cursor=pointer]:
      - /url: /
      - generic [aria-hidden] [ref=e9]: CMC
      - generic [ref=e10]:
        - text: Capital Medical Center
        - generic [ref=e11]: Identidad gráfica provisional
    - navigation "Navegación principal" [ref=e12]:
      - link "La institución" [ref=e13] [cursor=pointer]:
        - /url: /#institucion
      - link "Ubicación y contacto" [ref=e14] [cursor=pointer]:
        - /url: /#ubicacion
  - main [ref=e15]:
    - region "Capital Medical Center" [ref=e16]:
      - generic [ref=e17]:
        - paragraph [ref=e18]: Información institucional
        - heading "Capital Medical Center" [level=1] [ref=e19]
        - paragraph [ref=e20]: Una comunidad de consultorios en la Ciudad de México.
        - generic [ref=e21]:
          - link "Médicos y propietarios" [ref=e22] [cursor=pointer]:
            - /url: /acceso/
          - link "Acceso administrativo" [ref=e23] [cursor=pointer]:
            - /url: /acceso/
        - paragraph [ref=e24]: El portal privado se encuentra en preparación.
      - figure "Fotografía institucional pendiente de autorización" [ref=e25]:
        - generic [ref=e26]:
          - generic [ref=e27]: Recurso pendiente
          - paragraph [ref=e29]: Imagen institucional
          - generic [ref=e30]: Se incorporará una fotografía autorizada de la institución.
    - region "Un espacio compartido" [ref=e32]:
      - generic [ref=e33]:
        - paragraph [ref=e34]: La institución
        - heading "Un espacio compartido" [level=2] [ref=e35]
      - generic [ref=e36]:
        - paragraph [ref=e37]: Capital Medical Center es una torre de consultorios de consulta externa. Este espacio reúne información institucional y prepara el acceso para médicos, propietarios y personal administrativo.
        - paragraph [ref=e38]: Revolución 1225 · Ciudad de México
    - region "Ubicación y contacto" [ref=e39]:
      - generic [ref=e40]:
        - paragraph [ref=e41]: Encuéntranos
        - heading "Ubicación y contacto" [level=2] [ref=e42]
      - generic [ref=e43]:
        - generic [ref=e44]:
          - heading "Ubicación de la institución" [level=3] [ref=e45]
          - generic [ref=e46]:
            - generic [ref=e47]:
              - term [ref=e48]: Campus
              - definition [ref=e49]: Revolución 1225
            - generic [ref=e50]:
              - term [ref=e51]: Torre
              - definition [ref=e52]: CMC
            - generic [ref=e53]:
              - term [ref=e54]: Ciudad
              - definition [ref=e55]: Ciudad de México, México
          - paragraph [ref=e56]: La referencia de campus no constituye una dirección postal completa. La dirección está pendiente de confirmación.
        - generic [ref=e57]:
          - heading "Contacto con la administración" [level=3] [ref=e58]
          - paragraph [ref=e59]: Los medios de contacto se incorporarán una vez confirmados por la institución.
          - group [ref=e60]:
            - generic "Datos pendientes de confirmar" [active] [ref=e61] [cursor=pointer]
            - paragraph [ref=e62]: Dirección postal completa, teléfono y correo de la administración.
            - paragraph [ref=e63]: Esta demostración no solicita datos personales.
  - contentinfo [ref=e64]:
    - generic [ref=e65]:
      - paragraph [ref=e66]: Capital Medical Center
      - link "Aviso de privacidad" [ref=e67] [cursor=pointer]:
        - /url: /aviso-de-privacidad/
    - generic [ref=e68]:
      - paragraph [ref=e69]: Ciudad de México · México
      - paragraph [ref=e70]: Plataforma AstroNexus · Tecnología de Astrogato Labs
```

# Test source

```ts
  1   | import { test, expect } from '@playwright/test';
  2   | import AxeBuilder from '@axe-core/playwright';
  3   | import { createConnection } from 'node:net';
  4   | import { mkdirSync, writeFileSync } from 'node:fs';
  5   | import { resolve } from 'node:path';
  6   |
  7   | const output = resolve('../../reports/F0.2');
  8   | mkdirSync(resolve(output, 'screenshots'), { recursive: true });
  9   | mkdirSync(resolve(output, 'accessibility'), { recursive: true });
  10  | const routes = [
  11  |   { path: '/', name: 'home', title: 'Capital Medical Center', status: 200 },
  12  |   { path: '/acceso/', name: 'access', title: 'El portal privado está en preparación', status: 200 },
  13  |   { path: '/aviso-de-privacidad/', name: 'privacy', title: 'Aviso de privacidad', status: 200 },
  14  |   { path: '/ruta-inexistente/', name: 'not-found', title: 'No encontramos esta página', status: 404 },
  15  | ];
  16  |
  17  | for (const route of routes) {
  18  |   test(`HP-A11Y-001/002/003/007/009/014: ${route.name}`, async ({ page }) => {
  19  |     const response = await page.goto(route.path);
  20  |     expect(response?.status()).toBe(route.status);
  21  |     await expect(page.getByRole('heading', { level: 1 })).toHaveText(route.title);
  22  |     await expect(page.locator('html')).toHaveAttribute('lang', 'es-MX');
  23  |     await expect(page.getByRole('main')).toHaveCount(1);
  24  |     await expect(page.getByRole('navigation', { name: 'Navegación principal' })).toHaveCount(1);
  25  |     await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex, nofollow');
  26  |     await expect(page).toHaveTitle(/Demostración/);
  27  |     const audit = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  28  |     writeFileSync(resolve(output, `accessibility/axe-${route.name}.json`), JSON.stringify({ url: route.path, violations: audit.violations, incomplete: audit.incomplete.map(item => ({ id: item.id, description: item.description })), passes: audit.passes.map(item => item.id) }, null, 2));
  29  |     expect(audit.violations).toEqual([]);
  30  |     if (route.name === 'privacy' || route.name === 'not-found') await page.screenshot({ path: resolve(output, `screenshots/${route.name === 'privacy' ? 'privacy-desktop' : 'not-found'}.png`), fullPage: true });
  31  |   });
  32  | }
  33  |
  34  | const viewports = [
  35  |   { width: 320, height: 568, name: 'mobile-small' }, { width: 375, height: 812, name: 'mobile-375' },
  36  |   { width: 390, height: 844, name: 'mobile' }, { width: 768, height: 1024, name: 'tablet' },
  37  |   { width: 1366, height: 768, name: 'laptop' }, { width: 1920, height: 1080, name: 'desktop' },
  38  | ];
  39  | for (const viewport of viewports) {
  40  |   test(`HP-008/023 responsive ${viewport.width}x${viewport.height}`, async ({ page }) => {
  41  |     await page.setViewportSize(viewport); await page.goto('/');
  42  |     expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  43  |     await expect(page.getByRole('link', { name: 'Médicos y propietarios', exact: true })).toBeVisible();
  44  |     const controls = await page.locator('a, summary').evaluateAll(elements => elements.filter(element => !element.classList.contains('skip-link')).map(element => { const box = element.getBoundingClientRect(); return { width: box.width, height: box.height }; }));
  45  |     expect(controls.every(box => box.width >= 44 && box.height >= 44)).toBeTruthy();
  46  |     await page.screenshot({ path: resolve(output, `screenshots/home-${viewport.name}.png`), fullPage: true });
  47  |   });
  48  | }
  49  |
  50  | test('HP-005/006 access routes work without requesting credentials', async ({ page }) => {
  51  |   await page.goto('/'); await page.getByRole('link', { name: 'Médicos y propietarios', exact: true }).click();
  52  |   await expect(page).toHaveURL(/\/acceso\/$/); await expect(page.locator('form, input, textarea')).toHaveCount(0);
  53  |   await page.getByRole('link', { name: 'Volver al inicio', exact: true }).click();
  54  |   await page.getByRole('link', { name: 'Acceso administrativo', exact: true }).click();
  55  |   await expect(page).toHaveURL(/\/acceso\/$/);
  56  |   await page.setViewportSize({ width: 390, height: 844 });
  57  |   await page.screenshot({ path: resolve(output, 'screenshots/access-mobile.png'), fullPage: true });
  58  | });
  59  |
  60  | test('HP-019/021/022 no external requests, tracking, data capture or fake contacts', async ({ page, context }) => {
  61  |   const external: string[] = [];
  62  |   page.on('request', request => { if (!request.url().startsWith('http://127.0.0.1:4321/')) external.push(request.url()); });
  63  |   for (const route of routes) {
  64  |     await page.goto(route.path); await expect(page.locator('form, input, textarea, iframe, video, audio')).toHaveCount(0);
  65  |     await expect(page.locator('a[href=""], a[href="#"], a[href^="mailto:"], a[href^="tel:"]')).toHaveCount(0);
  66  |     await expect(page.locator('script[src], link[href^="https:"], img[src^="https:"]')).toHaveCount(0);
  67  |   }
  68  |   expect(external).toEqual([]); expect(await context.cookies()).toEqual([]);
  69  |   expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
  70  |   const robots = await page.request.get('/robots.txt'); expect(await robots.text()).toContain('Disallow: /');
  71  | });
  72  |
  73  | test('HP-A11Y-004/005/006/016 keyboard reaches all controls without traps', async ({ page }) => {
  74  |   await page.goto('/'); await page.keyboard.press('Tab');
  75  |   await expect(page.getByRole('link', { name: 'Saltar al contenido' })).toBeFocused();
  76  |   await page.keyboard.press('Enter'); await expect(page.getByRole('main')).toBeFocused();
  77  |   for (const name of ['Médicos y propietarios', 'Acceso administrativo']) {
  78  |     await page.keyboard.press('Tab'); await expect(page.getByRole('link', { name, exact: true })).toBeFocused();
  79  |     expect(await page.locator(':focus').evaluate(element => getComputedStyle(element).outlineWidth)).toBe('3px');
  80  |   }
  81  |   await page.keyboard.press('Tab'); await expect(page.locator('summary')).toBeFocused();
  82  |   await page.keyboard.press('Enter'); await expect(page.locator('details')).toHaveAttribute('open', '');
> 83  |   expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      |                                                                 ^ Error: expect(received).toEqual(expected) // deep equality
  84  |   await page.keyboard.press('Tab'); await expect(page.getByRole('link', { name: 'Aviso de privacidad', exact: true })).toBeFocused();
  85  |   await page.keyboard.press('Shift+Tab'); await expect(page.locator('summary')).toBeFocused();
  86  | });
  87  |
  88  | test('HP-A11Y-010/011/013/015 orientation, enlarged text and reduced motion', async ({ page }) => {
  89  |   await page.emulateMedia({ reducedMotion: 'reduce' });
  90  |   for (const route of routes) {
  91  |     await page.setViewportSize({ width: 320, height: 568 }); await page.goto(route.path);
  92  |     await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
  93  |     expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  94  |     if (route.name === 'home') await page.screenshot({ path: resolve(output, 'screenshots/home-zoom-200.png'), fullPage: true });
  95  |     await page.setViewportSize({ width: 844, height: 390 });
  96  |     expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  97  |     expect(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches)).toBeTruthy();
  98  |   }
  99  | });
  100 |
  101 | test('HP-A11Y high contrast retains content and visible controls', async ({ page }) => {
  102 |   await page.emulateMedia({ forcedColors: 'active' }); await page.goto('/');
  103 |   await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  104 |   await expect(page.getByRole('link', { name: 'Médicos y propietarios', exact: true })).toBeVisible();
  105 |   await page.screenshot({ path: resolve(output, 'screenshots/home-high-contrast.png'), fullPage: true });
  106 | });
  107 |
  108 | test('HP-009 static portal with Django and PostgreSQL stopped', async ({ page }) => {
  109 |   async function open(port: number): Promise<boolean> {
  110 |     return new Promise(resolve => {
  111 |       const socket = createConnection({ port, host: '127.0.0.1' });
  112 |       socket.setTimeout(1000);
  113 |       socket.on('connect', () => { socket.destroy(); resolve(true); });
  114 |       socket.on('error', () => resolve(false));
  115 |       socket.on('timeout', () => { socket.destroy(); resolve(false); });
  116 |     });
  117 |   }
  118 |   expect(await open(8000)).toBe(false); expect(await open(55432)).toBe(false);
  119 |   await page.goto('/'); await expect(page.getByRole('heading', { level: 1 })).toHaveText('Capital Medical Center');
  120 | });
  121 |
  122 | test('HP performance: local laboratory LCP and CLS, no field INP claim', async ({ page }) => {
  123 |   await page.addInitScript(() => {
  124 |     const metrics = { lcp: 0, cls: 0 };
  125 |     Object.assign(window, { __lab: metrics });
  126 |     new PerformanceObserver(list => { for (const entry of list.getEntries()) metrics.lcp = entry.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
  127 |     new PerformanceObserver(list => { for (const entry of list.getEntries() as any[]) if (!entry.hadRecentInput) metrics.cls += entry.value; }).observe({ type: 'layout-shift', buffered: true });
  128 |   });
  129 |   await page.goto('/'); await page.waitForFunction(() => (window as any).__lab.lcp > 0);
  130 |   const metrics = await page.evaluate(() => ({ ...(window as any).__lab, resources: performance.getEntriesByType('resource').length }));
  131 |   writeFileSync(resolve(output, 'performance.json'), JSON.stringify({ kind: 'single_local_laboratory_sample', ...metrics, lcp_unit: 'milliseconds', inp: null, field_data: false, throttling: 'none', viewport: page.viewportSize() }, null, 2));
  132 |   expect(metrics.lcp).toBeGreaterThan(0);
  133 | });
  134 |
```
