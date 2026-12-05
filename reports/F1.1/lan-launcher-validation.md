# Acceso LAN desde iniciar_sistema.bat

Fecha: 4 de diciembre de 2026, America/Mexico_City. Solicitud: acceder al portal
desde un celular en la misma red y mostrar la dirección Network como en Astro.

El lanzador conserva la construcción DEMO y la apertura automática del navegador.
Ahora usa `preview:lan`, definido como `astro preview --host 0.0.0.0`, en el puerto
4321. La dirección de red se obtiene de la salida de Astro; no se fija la IP de
la captura. El comando `preview` anterior permanece en loopback. No cambian
dependencias, lockfiles, Django, PostgreSQL, reglas del firewall ni decisiones
arquitectónicas. README y riesgo R17 documentan el acceso desde la red.

## Verificación ejecutada

Había un servidor del usuario escuchando en `127.0.0.1:4321`; se conservó. Se
construyó la DEMO en una salida aislada dentro de `.cache/` y se ejecutó el nuevo
script en el puerto 14321 con `--ignore-lock`, exclusivamente para permitir esta
prueba simultánea sin sustituir el bloqueo del servidor existente. El lanzador
normal no usa esa opción. Solo se detuvo el proceso de prueba y sus hijos.

[Evidencia JSON con comandos y timestamp UTC](lan-launcher-validation.json).

| ID | Estado | Comando / evidencia |
|---|---|---|
| LAN-001 | PASS | `iniciar_sistema.bat --help`: ayuda actualizada y código 0 |
| LAN-002 | PASS | `npm.cmd --prefix frontend/public-site run preview:lan -- --help`: un solo argumento host, `0.0.0.0` |
| LAN-003 | PASS | `npm.cmd --prefix frontend/public-site run build`, con `SITE_MODE=DEMO` y `SITE_OUTPUT_DIR` aislado: cuatro páginas construidas |
| LAN-004 | PASS | `npm.cmd --prefix frontend/public-site run preview:lan -- --port 14321 --ignore-lock`: escucha `0.0.0.0:14321` y URL Network visible |
| LAN-HTTP-1–3 | PASS | `Invoke-WebRequest` a `/`, `/acceso/` y `/aviso-de-privacidad/` mediante `127.0.0.1:14321`: HTTP 200; IDs individuales en JSON |
| LAN-HTTP-4–6 | PASS | Las mismas rutas mediante `192.168.1.80:14321`: HTTP 200; IDs individuales en JSON |
| LAN-005 | PASS | `IPGlobalProperties.GetActiveTcpListeners()`: servidor original en 4321 conservado y puerto temporal liberado |
| LAN-006 | PASS | `git diff --check`; revisión de diff: sin errores de espacios ni cambios en informes/evidencias de F0.0/F0.1/F0.2 o lockfiles |
| LAN-007 | NOT RUN | Acceso desde un celular físico: la prueba HTTP por IP LAN se hizo desde la computadora; no prueba firewall entrante ni aislamiento Wi-Fi entre dispositivos |
| LAN-008 | NOT RUN | Apertura automática del navegador: se conserva `--open`; la prueba usó el servidor sin esa opción |
| LAN-009 | NOT RUN | uv sync, pytest, Ruff, mypy, Django/migraciones, Compose, Playwright/axe y auditorías: no se reejecutó la batería de la aplicación por este cambio del lanzador; resultados históricos preservados |

El primer intento de recopilar la evidencia terminó en FAIL porque stdout estaba
abierto por el proceso. Las solicitudes HTTP ya respondían; se repitió la prueba
y se leyó el archivo tras detener únicamente el proceso de prueba. La consulta
inicial de red por CIM quedó bloqueada en el sandbox; la validación final usó
las API de red de .NET con permiso de ejecución fuera del sandbox.

## Uso y límites

Detener con Ctrl+C la ventana del servidor anterior y abrir de nuevo
`iniciar_sistema.bat`. Con la configuración de red observada, la dirección será
`http://192.168.1.80:4321/`. Usar siempre el valor Network mostrado al arrancar,
porque DHCP o un cambio de red pueden modificar la dirección. Mantener PC y
celular en la misma red; permitir Node.js en redes privadas si Windows lo pide.
El acceso físico desde el celular queda pendiente de comprobación por el usuario.
No se alteraron sus archivos Excel ni informes de operaciones inmobiliarias.
