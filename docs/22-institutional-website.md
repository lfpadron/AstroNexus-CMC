# Portal institucional F0.2

Estado: demostración local lista para revisión; publicación BLOCKED. No es un expediente clínico ni un portal privado operativo. La entrega mantiene WARNING por validaciones humanas, Docker y Ubuntu independiente pendientes.

## Arquitectura y rutas

Astro estático existente, sin SSR ni nuevos paquetes. `institution.json` es la fuente institucional compartida; `institution.schema.json` define el contrato. `src/lib/institution.mjs` valida campos y condiciones antes del build. Su implementación soporta un subconjunto cerrado de JSON Schema y rechaza palabras clave desconocidas; no pretende ser un motor JSON Schema general.

| Elemento | Responsabilidad |
|---|---|
| Base.astro | Idioma, título, descripción, Open Graph, canonical condicionado, aviso DEMO, salto y main |
| Header.astro | Nombre/logotipo, navegación visible sin menú hamburguesa |
| InstitutionalImage.astro | Foto autorizada o marcador inequívoco, dimensiones, prioridad/carga diferida |
| Contact.astro | Campus separado de dirección postal y contactos confirmados |
| Footer.astro | Privacidad e identificación tecnológica configurable |
| tokens.css / brand.css | Escala y colores de F0.1 extendidos; ocho colores desde configuración |
| `/` | Presentación, accesos, institución, ubicación y contacto |
| `/acceso/` | Preparación del portal privado, sin credenciales ni cuentas |
| `/aviso-de-privacidad/` | Estado pendiente; no se presenta como texto legal aprobado |
| `/404.html` | Página accesible para rutas inexistentes con estado HTTP 404 |
| `/robots.txt` | Desalienta indexación de DEMO |

Las páginas son independientes de Django y PostgreSQL. Los enlaces privados se configuran sin cambiar componentes; hoy ambos apuntan a `/acceso/`. No hay directorio, publicidad médica, citas, mapas, analítica, cookies de seguimiento, fuentes remotas ni servicios externos durante la navegación ordinaria.

## Construcción y ejecución

Desde la raíz, Node 24 y npm 11:

```powershell
npm.cmd --prefix frontend/public-site ci
npm.cmd --prefix frontend/public-site run build
npm.cmd --prefix frontend/public-site run preview -- --host 127.0.0.1 --port 4321
```

Visitar <http://127.0.0.1:4321/>. Ctrl+C detiene preview. `npm run dev -- --host 127.0.0.1 --port 4321`, dentro del frontend, ofrece recarga para edición; preview sirve el build validado. No usar `--host 0.0.0.0` en el host.

Alternativa Podman, desde la raíz con `.env` local preparado según README y la máquina existente activa:

```powershell
uv sync --locked
podman build -t localhost/astronexus-cmc_public:0.1 -f infrastructure/containers/public.Containerfile .
uv run python scripts/compose.py up -d --no-build public
```

La interpolación del Compose compartido exige `.env`, aunque el servicio public no recibe esas variables ni depende de db/backend. Su único puerto publicado está ligado a `127.0.0.1:4321`. El contenedor usa UID 10001, filesystem de solo lectura, capacidades retiradas y red del proyecto. Al terminar: `uv run python scripts/compose.py down`, sin `-v`.

El servidor Python local se amplió para servir el archivo 404 con estado correcto, rechazar listado de directorios y no registrar rutas de solicitudes. Tiene pruebas HTTP directas. No se propone como servidor de producción.

## Modalidades y seguridad

DEMO permite recursos pendientes identificados, aviso visible y `noindex, nofollow`; robots usa `Disallow: /`. Estas directivas no son controles de acceso. No se configura un dominio ficticio ni canonical en DEMO.

PUBLICATION exige identidad y contenido confirmados, logo/favicon/fotos locales con textos alternativos, dirección y contactos válidos, aviso aprobado, dominio HTTPS y autorización explícita con referencia/fecha UTC. Una persona autorizada debe verificar la veracidad y los derechos: cambiar un booleano no crea una aprobación institucional. `build:publication` falla antes de generar páginas si faltan requisitos. No hay mecanismo de despliegue.

Para un despliegue futuro autorizado, evaluar en Nginx/servidor estático: HTTPS, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy: camera=(), microphone=(), geolocation=()` y CSP `default-src 'none'; img-src 'self'; style-src 'self' <hashes-de-estilos-inline>; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`. El layout genera variables de color en un atributo style; un CSP estricto necesita hashes exactos con soporte de atributos o extraerlos a CSS durante una futura preparación de producción. No habilitar scripts por comodidad. Considerar HSTS solo cuando HTTPS esté verificado en el dominio definitivo. Son recomendaciones pendientes; no se afirma que estén activas en producción. El servidor Python local aplica únicamente nosniff y no-referrer.

El build distribuye HTML, CSS, favicon y robots. `.dockerignore` excluye `.env*`, entornos, cachés, node_modules, builds, reportes y backups; la imagen final copia solo dist y el servidor local. El escáner revisa extensiones, patrones privados, scripts/formularios y URLs externas; además se compararon valores secretos locales sin imprimirlos. No constituye una garantía contra todo contenido malicioso futuro: revisar cada recurso oficial antes de incorporarlo.

## Pruebas y límites

```powershell
npm.cmd --prefix frontend/public-site run validate:content
npm.cmd --prefix frontend/public-site run validate:publication
npm.cmd --prefix frontend/public-site run test:unit
npm.cmd --prefix frontend/public-site run check:dist
```

La segunda orden debe terminar con código 1 mientras falten requisitos: es el rechazo esperado. Las 13 pruebas Node incluyen un build PUBLICATION con identidad y archivos sintéticos, aislado en `.cache/content-fixture`, sin alterar el JSON institucional ni el dist ordinario. Las variables `INSTITUTION_CONFIG`, `INSTITUTION_PUBLIC_DIR` y `SITE_OUTPUT_DIR` se usan para esa prueba; no deben apuntar a documentos privados.

Playwright necesita Chromium local y puertos 8000, 55432 y 4321 libres antes de iniciar su servidor. Desde raíz, detener primero Compose y preview; después:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.cache/ms-playwright'
npm.cmd --prefix frontend/public-site run test:e2e
```

21 casos: cuatro acumulados y 17 nuevos. Axe sin exclusiones en las cuatro rutas y con el detalle desplegado; teclado, seis viewports, texto 200%, orientación horizontal, movimiento reducido y alto contraste. La captura `home-zoom-200.png` es ampliación de fuente al 200% sobre 320 CSS px, no una prueba humana del zoom del navegador. En esa combinación extrema algunas palabras se dividen y se requiere mucho desplazamiento vertical, sin ocultar controles. Revisar comodidad humana antes de publicar.

Las 49 pruebas Python incluyen las 44 originales con PostgreSQL real y cinco del servidor estático. El umbral continúa en 90%; cobertura total 96.07%, sin atribuirla al frontend. La suite original protege identidad, permisos, auditoría directa SQL y restauración aislada.

`reports/F0.2/manual-accessibility-checklist.md` mantiene seis verificaciones NOT RUN. Axe, emulación y revisión de imágenes asistida no acreditan conformidad WCAG completa. La evidencia inicial de un fallo de accesibilidad se conserva; se corrigieron el nombre accesible y el landmark antes de aprobar la segunda ejecución.

## Adaptaciones de las pruebas originales

| Prueba F0.1 | Cambio y motivo | Garantía preservada | Evidencia actual |
|---|---|---|---|
| A11Y-001/002/006/009 | Sin cambio sustantivo de expectativa | Semántica, idioma y axe | foundation.spec.ts; playwright.json |
| A11Y-003/004/005 | Tras saltar al main, visitar los dos nuevos accesos antes del summary | Orden real de Tab, salto, foco y disclosure nativo | foundation.spec.ts; playwright.json |
| A11Y-007/008 | Sin cambio de requisito | 320px, fuente 200%, reduced motion | foundation.spec.ts; playwright.json |
| M01 smoke | Sustituir texto de demo técnica por foto pendiente y CTA funcional; nueva ruta de captura | Astro visible independiente del backend | foundation.spec.ts; foundation-regression.png |

Los 44 tests Python originales no se alteraron. El script de backup solo cambió la ruta del reporte a F0.2; no el dump, restauración, comprobaciones ni privilegios. La regresión previa al primer commit se ejecutó sobre las expectativas antiguas con salidas separadas. Evidencias históricas permanecen en su ubicación original.


## Avance F1.2 — 6 de diciembre de 2026

El sitio público conserva su independencia. F1.2 agrega una opción de enlace local explícita solo para build DEMO, documentada en 36 y 37. PUBLICATION sigue bloqueada por contenido/recursos/autorización pendientes.
