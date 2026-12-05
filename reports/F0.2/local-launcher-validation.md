# Lanzador local de AstroNexus CMC

Fecha: 4 de diciembre de 2026, America/Mexico_City. Cambio solicitado:
crear `iniciar_sistema.bat` para iniciar el portal y abrir el navegador.

El lanzador se ubica en la raíz mediante su propia ruta, comprueba Node/npm,
instala dependencias locales con `npm ci` únicamente si falta Astro, construye
la DEMO y ejecuta `preview --port 4321 --open`. El host `127.0.0.1` ya está
configurado en el script npm; se evita duplicarlo. `--no-open` permite la
verificación sin abrir el navegador. Los errores conservan abierta la consola.
El usuario detiene el servidor con Ctrl+C.

## Evidencias

[Resultados HTTP y timestamp UTC](local-launcher-validation.json). Se conservan
los cambios anteriores de GitHub, el informe F0.0/F0.1 y las evidencias de la raíz
de `reports/`. No hay cambios de arquitectura, dependencias ni decisiones ADR.

| ID | Estado | Comando | Evidencia |
|---|---|---|---|
| LOCAL-001 | PASS | `iniciar_sistema.bat --help` | Ayuda y código 0 |
| LOCAL-002 | PASS | `iniciar_sistema.bat --no-open` | Build DEMO de cuatro páginas y servidor listo |
| LOCAL-HTTP-1 | PASS | `Invoke-WebRequest http://127.0.0.1:4321/` | HTTP 200 |
| LOCAL-HTTP-2 | PASS | `Invoke-WebRequest http://127.0.0.1:4321/acceso/` | HTTP 200 |
| LOCAL-HTTP-3 | PASS | `Invoke-WebRequest http://127.0.0.1:4321/aviso-de-privacidad/` | HTTP 200 |
| LOCAL-003 | PASS | `Get-NetTCPConnection -LocalPort 4321 -State Listen` | Escucha en loopback; servidor de prueba detenido al finalizar |
| LOCAL-004 | PASS | `git diff --check` | Sin errores de espacios |
| LOCAL-005 | NOT RUN | `iniciar_sistema.bat` sin opciones | Apertura del navegador no ejecutada; `--open` confirmado en la ayuda de Astro instalada |
| LOCAL-006 | NOT RUN | `npm ci` desde el lanzador | Dependencias ya instaladas; rama de instalación no ejercitada |
| LOCAL-007 | NOT RUN | uv sync, pytest, Ruff, mypy, Django/migraciones, Compose, Playwright/axe y auditorías | Cambio acotado al lanzador y documentación; no se renuevan los resultados históricos de la aplicación |

Los intentos iniciales HTTP quedaron bloqueados por el sandbox o fallaron con
el argumento host duplicado. La prueba final se ejecutó fuera del sandbox,
usando el host definido por npm, y aprobó las tres rutas. Solo se detuvieron los
procesos de esta prueba. La comprobación no representa despliegue, publicación,
aprobación institucional ni inicio de F1.1.
