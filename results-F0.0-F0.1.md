# AstroNexus CMC — resultados F0.0 y F0.1

Fecha: 4 de diciembre de 2026, America/Mexico_City. Desarrollado por Astrogato Labs.

## 1. Resumen ejecutivo

**WARNING — fundamentos utilizables localmente, con limitaciones explícitas.** Se implementaron únicamente F0.0/F0.1. Django, Astro y PostgreSQL funcionaron en localhost; auditoría probada contra PostgreSQL, respaldo/restauración aislada y persistencia verificados. No se publicó ni desplegó código, no hubo correo real ni llamadas a servicios de IA de la aplicación.

Resultado automatizado final: **44 pruebas Python y 4 Playwright aprobadas; 0 fallidas, 0 omitidas**. Cobertura Python propia: **98,02%**. Pendientes: **8 comprobaciones efectivas** (6 humanas de accesibilidad, motor Docker, host Ubuntu independiente). No son pruebas aprobadas. El resultado no acredita operación real, conformidad WCAG completa ni cumplimiento legal integral.

## 2. Estado inicial

El directorio autorizado estaba vacío, sin archivos previos ni repositorio Git. Se inspeccionaron herramientas y el documento adjunto antes de editar. No hubo contenido previo que preservar o sobrescribir. Se inicializó posteriormente Git local en rama `main`, sin commits, remotos ni publicación. No se inspeccionó ni modificó código de otros proyectos.

## 3. Herramientas y versiones

| Componente | Versión comprobada |
|---|---|
| Host | Windows / PowerShell |
| Python / uv | 3.14.3 / 0.11.15 |
| Node / npm | 24.14.0 / 11.9.0 |
| Django / DRF / psycopg | 5.2.20 / 3.18.3 / 3.3.9 |
| PostgreSQL | 17.12, contenedor Linux Debian |
| Astro | 7.4.14 |
| Playwright / axe-core integración | 1.65.2 / 4.14.1 |
| Podman / proveedor local | 6.1.4 rootless / podman-compose 1.6.0 |
| Docker Compose | 2.40.3; sin motor Docker operativo |
| pytest / pytest-django / pytest-cov | 9.2.0 / 4.14.0 / 7.1.0 |
| Ruff / mypy | 0.17.6 / 2.4.1 |

Evidencia: [environment.json](reports/environment.json), `uv.lock`, `package-lock.json`. Compatibilidad oficial enlazada en [entorno](docs/19-development-environment.md). Se mantuvo Python 3.14. Los parches exactos se resolvieron desde registros oficiales y se ejecutaron localmente; no se usaron prereleases.

## 4. Decisiones arquitectónicas

Monolito modular; REST `/api/v1/`; Astro estático independiente; Templates para base privada; UUID separado del correo; PostgreSQL real; autorización denegada por defecto; separación operación/migración; auditoría con listas cerradas y triggers; configuración institucional fuera del código; uv/npm reproducibles; proveedores e infraestructura locales. ADR-001–004 documentan alternativas y límites.

## 5. Archivos creados y modificados

Todos los entregables fueron **creados** en esta ejecución; las correcciones posteriores se aplicaron a esos mismos archivos. Inventario completo: [file-manifest.json](reports/file-manifest.json). Archivos principales: README, AGENTS, pyproject/uv.lock, package.json/package-lock, Compose, configuración institucional, apps core/audit, migraciones, demos, scripts, pruebas y documentación.

Artefactos locales excluidos de distribución: `.env` con secretos generados de desarrollo, `.venv`, `.cache`, `node_modules`, `dist`, backups y cachés de herramientas. Ningún secreto real fue incorporado a fuentes o reportes. Se verificó `git check-ignore` y comparación de secretos locales contra fuentes; no existe historial remoto ni credenciales de terceros.

## 6. Estructura final

```text
AstroNexus-CMC/
├── README.md, AGENTS.md, results-F0.0-F0.1.md
├── pyproject.toml, uv.lock, .python-version, .env.example
├── compose.yaml, institution.json, .gitignore, .dockerignore, .editorconfig
├── backend/
│   ├── manage.py, config/settings/, config/environment.py
│   ├── apps/core/, apps/audit/, migraciones iniciales
│   └── templates/demo.html, static/foundation.css
├── frontend/public-site/  # Astro, lockfile, tokens, Playwright
├── infrastructure/containers/, infrastructure/postgres/
├── scripts/  # entorno, Compose, grants, respaldo/restauración
├── tests/  # fundamentos, configuración y operaciones
├── docs/  # 00–21 y cuatro ADR
└── reports/  # criterios, pruebas, cobertura, auditorías e inventario
```

## 7. Documentación generada

Se crearon los **22 documentos 00–21** de la estructura solicitada, más **4 ADR**. Incluyen módulos M00–M10, diagramas Mermaid, relaciones, permisos, transiciones, ciclo documental, contratos, riesgos R01–R24 más R25, trazabilidad de pruebas futuras, roadmap, entorno, accesibilidad y recuperación. Se diferencian aprobaciones, propuestas, preparación, código y evidencia. Véase [alcance](docs/01-functional-scope.md) y [criterios](docs/15-acceptance-criteria.md).

## 8. Componentes implementados

- Django con settings development/test/migration/production, variables requeridas, i18n es-MX, timestamps UTC y presentación México; errores genéricos y logs JSON acotados.
- Salud liveness sin DB y readiness que consulta la tabla de identidad, respuestas mínimas y no-store; correlación generada en servidor.
- Usuario personalizado UUID, correo único case-insensitive y hash Django desde primera migración. Sin registro, login de interfaz, admin ni roles operativos.
- Auditoría mínima con UUID, timestamp impuesto por PostgreSQL, actor/institución opcionales, entidad, canal, correlación y metadatos cerrados. Restricciones contra modificación, borrado y truncado en DB.
- Astro estático con layout, tokens, marca provisional identificada, semántica, idioma, teclado, foco, salto y reflujo; demostración Templates privada.
- Contenedores locales OCI, DB persistente, redes internas, puertos loopback, health checks, apps UID 10001/readonly/sin capacidades, separación de credenciales y grants mínimos.
- Scripts portables de inicialización, Compose, permisos y dump/restore aislado; pruebas Python y navegador.

## 9. Preparado, sin implementación funcional

Catálogo, contactos/perfiles/roles e invitaciones, MFA, relaciones de propiedad/ocupación, tickets, versiones/audiencias/lectura documental, IA/calendario, notificaciones, tableros, PWA, Flutter y contratos con control de acceso. No se instalaron Redis, Celery, S3, HTMX sin caso de uso ni SDK de IA. Tampoco se construyó el home institucional definitivo.

## 10. Servicios ejecutados

Máquina Podman existente iniciada en modo rootless; exclusivamente servicios Compose del proyecto: PostgreSQL 17.12, Django y sitio estático. También se ejecutó Astro preview temporal mediante Playwright y Chromium local. Las imágenes Linux se construyeron desde los lockfiles. Respuestas HTTP 200 verificadas en `/`, `/api/v1/health/live/`, `/api/v1/health/ready/` y portal Astro. Véase [containers.json](reports/containers.json).

## 11. Comandos de validación

Desde raíz, con permisos de conexión local donde el sandbox los requiera:

```powershell
uv sync --locked
uv lock --check
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run python backend/manage.py check
uv run python backend/manage.py makemigrations --check --dry-run
uv run python backend/manage.py check --deploy --settings=config.settings.production --fail-level WARNING
docker compose config --quiet
uv run python scripts/compose.py build
uv run python scripts/compose.py up -d --no-build
uv run python scripts/compose.py down
npm --prefix frontend/public-site ci
npm --prefix frontend/public-site run build
# En frontend/public-site, con navegador local instalado:
npm run test:e2e
uv run pip-audit --format json --output reports/python-audit.json
npm --prefix frontend/public-site audit --json
```

El check de producción se ejecutó con origen HTTPS y ruta CA **sintéticos**, sin conexión TLS productiva ni despliegue. El informe de calidad conserva argumentos, exit codes y salida: [checks.json](reports/checks.json). No se interpreta el último exit code de un bloque como aprobación de los anteriores.

## 12. Resultados de pruebas

**44/44 pytest + 4/4 Playwright = 48 aprobadas; 0 fallidas y 0 omitidas en la batería final.** Pytest usa PostgreSQL en `test_astronexus_cmc`, distinto de desarrollo; no SQLite. Prueba operativa separada utiliza el origen de desarrollo exclusivamente sintético para verificar grants y backup/restore. Mocks solo cubren redacción de errores/salida y aborto de lanzamiento; no sustituyen integración DB ni restauración.

Evidencia: [pytest.xml](reports/pytest.xml), [playwright.json](reports/playwright.json), [backup.json](reports/backup.json). La lectura documental de requisitos y los checks de calidad no se suman a esas 48 pruebas.

## 13. Cobertura

**98,02%** de líneas Python propias medidas; umbral mínimo 90% aplicado en pytest. Se incluyen core, audit, validadores de configuración, settings con condiciones y scripts operativos. Sin cobertura de ramas declarada. Excluidos: migraciones generadas/SQL verificadas con pruebas DB, `AppConfig`, módulos vacíos, wiring de URLs/WSGI y settings puramente declarativos; `manage.py` es un entrypoint sin lógica de negocio. Los bloques CLI `__main__` se ejercitaron por comandos y se excluyen de la métrica de funciones. No se excluyen rutas difíciles para forzar el umbral.

La protección del trigger SQL no es medible por coverage.py; se prueba con INSERT masivo/UPDATE/DELETE/TRUNCATE contra PostgreSQL. [coverage.json](reports/coverage.json) y [coverage.xml](reports/coverage.xml) detallan líneas medidas/no cubiertas.

## 14. Linting, tipado y dependencias

Ruff check y format check: PASS. mypy estricto: PASS sobre 32 fuentes, sin exclusiones indiscriminadas ni silencios de errores. Django system check, migraciones consistentes y check de despliegue: PASS. Astro build: PASS en Windows y contenedor Linux. npm ci y uv locked: PASS; reconstrucción adicional en entorno vacío registrada.

Auditorías Python/npm: **cero vulnerabilidades conocidas reportadas** para lo consultado en esta ejecución. No implica garantía futura ni auditoría del SO/imágenes OCI. Fuentes: [python-audit.json](reports/python-audit.json), [npm-audit.json](reports/npm-audit.json).

## 15. Accesibilidad

Playwright/axe: PASS para landmarks/idioma, teclado/foco/salto/disclosure, contraste detectable, 320px con texto 200%, movimiento reducido y smoke estático. Se corrigió el desbordamiento detectado en la primera pasada. Se inspeccionó visualmente [la captura de demostración](reports/public-desktop.png).

**No se declara conformidad completa WCAG 2.2 AA.** Quedan NOT RUN humanos: teclado integral, lector de pantalla, ampliación, reflujo, contraste de todos los estados y táctil real. Errores de formularios: NOT APPLICABLE en esta demo sin formularios. Checklist en [18-accessibility-standard.md](docs/18-accessibility-standard.md).

## 16. Respaldos y restauración

PASS: dump custom, restauración en nueva DB `restore_check_<uuid>`, comparación de conteos y SHA-256 de filas por tabla y comprobación de origen inalterado. No se restauró sobre la base original ni se borraron volúmenes. Se conservaron dumps y DB aisladas para revisión; el reporte final identifica el último destino. Datos exclusivamente sintéticos, sin cuentas personales.

La prueba no cubre cifrado/offsite, recuperación de archivos externos, custodia de claves o RPO/RTO productivos. Requiere ventana sin escrituras para la comparación. Ver [procedimiento](docs/20-backup-and-recovery.md) y [backup.json](reports/backup.json).

## 17. Podman y Docker

**Podman: validado efectivamente**, rootless, build/start/health/stop/persistencia y restore. El proveedor predeterminado Docker Compose no pudo usar el named pipe de Windows; se resolvió con podman-compose local. Su detección errónea de rutas Windows como Git se evita mediante builds explícitos con rutas relativas dentro del wrapper. Redes web y DB internas evitan el fallo local nftables y eliminan salida innecesaria.

**Docker: configuración Compose validada; motor, build y ejecución NOT RUN** por ausencia de daemon. No se afirmó equivalencia efectiva entre motores. No se modificaron ajustes globales ni se instalaron herramientas globales.

## 18. Portabilidad

Validado: host Windows/PowerShell/Python 3.14 y construcción/ejecución de aplicaciones y PostgreSQL en contenedores Linux. Código usa pathlib, sin rutas de usuario/unidades fijas en fuentes. Bash documentado. **Host Ubuntu nativo, proveedor Compose allí y pytest completo en ese host: NOT RUN.** La ejecución Linux en contenedor no reemplaza esa validación.

## 19. Matriz de criterios

Los 57 criterios solicitados se registran individualmente en [validations.json](reports/validations.json). Matriz resumida completa:

| ID | Estado | Tipo | Evidencia / observación |
|---|---|---|---|
| ENV-001 | PASS | Instalación y revisión de fuentes | [Reconstrucción Python con uv](reports/checks.json) — 56 paquetes instalados en .cache/repro-venv inicialmente vacío; uv.lock sin modificación. |
| ENV-002 | PASS | Instalación y revisión de fuentes | [Lockfile Python consistente](reports/checks.json) — Resultado ejecutado; ver evidencia enlazada. |
| ENV-003 | PASS | Instalación y revisión de fuentes | [Reconstrucción JavaScript con npm ci](reports/checks.json) — Resultado ejecutado; ver evidencia enlazada. |
| ENV-004 | PASS | Instalación y revisión de fuentes | [Fuentes sin rutas absolutas del equipo](reports/checks.json) — Revisión de fuentes del proyecto: sin rutas de usuario/unidad fija; paths de reportes normalizados. |
| ENV-005 | PASS | Instalación y revisión de fuentes | [Herramientas y versiones documentadas](reports/checks.json) — Resultado ejecutado; ver evidencia enlazada. |
| CTR-001 | PASS | Integración de contenedores | [Configuración Compose válida](reports/containers.json) — Resultado ejecutado; ver evidencia enlazada. |
| CTR-002 | PASS | Integración de contenedores | [Construcción de imágenes OCI](reports/containers.json) — Build explícito Podman mediante wrapper por bug de rutas Windows en proveedor. |
| CTR-003 | PASS | Integración de contenedores | [Inicio de los tres servicios](reports/containers.json) — Resultado ejecutado; ver evidencia enlazada. |
| CTR-004 | PASS | Integración de contenedores | [Health checks saludables](reports/containers.json) — Resultado ejecutado; ver evidencia enlazada. |
| CTR-005 | PASS | Integración de contenedores | [Persistencia PostgreSQL tras down/up](reports/containers.json) — Conteo y UUID extremos de eventos iguales tras recrear contenedores; volumen conservado. |
| CTR-006 | PASS | Integración de contenedores | [Detención sin eliminar volumen](reports/containers.json) — Resultado ejecutado; ver evidencia enlazada. |
| CTR-007 | PASS | Integración de contenedores | [Sin contenedores privilegiados](reports/containers.json) — Apps UID 10001, readonly, sin capabilities; proceso PostgreSQL corre como postgres. |
| CTR-008 | NOT RUN | Integración de contenedores | [Compatibilidad efectiva Docker](reports/containers.json) — Motor Docker ausente. Sintaxis Compose aprobada; build/run Docker explícitamente pendientes, alternativa admitida por el mandato. |
| DB-001 | PASS | Integración PostgreSQL | [Conexión real PostgreSQL](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| DB-002 | PASS | Integración PostgreSQL | [Migraciones desde base vacía](reports/pytest.xml) — Migración inicial de desarrollo y recreación de test_astronexus_cmc en cada suite; sin SQLite. |
| DB-003 | PASS | Integración PostgreSQL | [Migraciones consistentes](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| DB-004 | PASS | Integración PostgreSQL | [Timestamps con zona y UTC](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| DB-005 | PASS | Integración PostgreSQL | [Separación de bases desarrollo/pruebas](reports/pytest.xml) — La prueba BAK usa además desarrollo sintético de manera explícita; restauración siempre en DB nueva. |
| SEC-001 | PASS | Pruebas automáticas y revisión | [Sin secretos reales en fuentes distribuidas](reports/pytest.xml) — Comparación contra secretos .env y revisión de fuentes; sin commits/remotos. No prueba ausencia universal de secretos desconocidos. |
| SEC-002 | PASS | Pruebas automáticas y revisión | [Producción sin DEBUG](reports/pytest.xml) — Check --deploy con valores sintéticos; no constituye despliegue HTTPS. |
| SEC-003 | PASS | Pruebas automáticas y revisión | [Validación de configuración requerida](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| SEC-004 | PASS | Pruebas automáticas y revisión | [Salud sin datos sensibles](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| SEC-005 | PASS | Pruebas automáticas y revisión | [Sin registro público ni admin publicado](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| SEC-006 | PASS | Pruebas automáticas y revisión | [Usuario personalizado desde migración inicial](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| SEC-007 | PASS | Pruebas automáticas y revisión | [UUID permanente separado del correo](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| SEC-008 | PASS | Pruebas automáticas y revisión | [Mínimo privilegio inicial](reports/pytest.xml) — DenyAll y rol runtime sin superuser/createdb/createrole; auditoría sin UPDATE/DELETE. |
| SEC-009 | PASS | Pruebas automáticas y revisión | [Auditoría de dependencias](reports/pytest.xml) — Cero vulnerabilidades conocidas Python/npm al consultar. SO/imágenes no escaneados. |
| AUD-001 | PASS | Pruebas PostgreSQL y revisión documental | [Creación de evento](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| AUD-002 | PASS | Pruebas PostgreSQL y revisión documental | [UUID único](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| AUD-003 | PASS | Pruebas PostgreSQL y revisión documental | [Timestamp UTC del servidor](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| AUD-004 | PASS | Pruebas PostgreSQL y revisión documental | [Correlación de petición/evento](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| AUD-005 | PASS | Pruebas PostgreSQL y revisión documental | [Metadatos estructurados y limitados](reports/pytest.xml) — Resultado ejecutado; ver evidencia enlazada. |
| AUD-006 | PASS | Pruebas PostgreSQL y revisión documental | [Rechazo de secretos/valores no aprobados](reports/pytest.xml) — Listas cerradas en aplicación y trigger, incluyendo inserción masiva. |
| AUD-007 | PASS | Pruebas PostgreSQL y revisión documental | [Protección contra cambios y eliminación](reports/pytest.xml) — UPDATE/DELETE/TRUNCATE por SQL y modificaciones de instancia rechazadas; no inviolabilidad frente a propietario. |
| AUD-008 | PASS | Pruebas PostgreSQL y revisión documental | [Límites de protección documentados](reports/pytest.xml) — Revisión documental, no prueba criptográfica. Operador privilegiado puede modificar protección. |
| A11Y-001 | PASS | Navegador automatizado; checklist documental | [HTML semántico](reports/playwright.json) — Resultado ejecutado; ver evidencia enlazada. |
| A11Y-002 | PASS | Navegador automatizado; checklist documental | [Idioma es-MX](reports/playwright.json) — Resultado ejecutado; ver evidencia enlazada. |
| A11Y-003 | PASS | Navegador automatizado; checklist documental | [Navegación por teclado](reports/playwright.json) — Secuencia de teclado automatizada; revisión humana integral NOT RUN. |
| A11Y-004 | PASS | Navegador automatizado; checklist documental | [Foco visible](reports/playwright.json) — Resultado ejecutado; ver evidencia enlazada. |
| A11Y-005 | PASS | Navegador automatizado; checklist documental | [Enlace para saltar contenido](reports/playwright.json) — Resultado ejecutado; ver evidencia enlazada. |
| A11Y-006 | PASS | Navegador automatizado; checklist documental | [Contraste detectable de componentes](reports/playwright.json) — Axe sin violaciones detectables; todos los estados y criterio humano pendientes. |
| A11Y-007 | PASS | Navegador automatizado; checklist documental | [Reflujo a 320px y texto 200%](reports/playwright.json) — Prueba combinada 320 CSS px y texto al 200%, sin desbordamiento horizontal. |
| A11Y-008 | PASS | Navegador automatizado; checklist documental | [Movimiento reducido](reports/playwright.json) — Media query emulada y CSS reduce animación/transición; demo sin animación. |
| A11Y-009 | PASS | Navegador automatizado; checklist documental | [Ejecución axe-core](reports/playwright.json) — Resultado ejecutado; ver evidencia enlazada. |
| A11Y-010 | PASS | Navegador automatizado; checklist documental | [Checklist manual disponible](reports/playwright.json) — Se creó checklist; no se afirma ejecución de sus seis comprobaciones humanas. |
| BAK-001 | PASS | Integración real PostgreSQL/pg_dump/pg_restore | [Generación de respaldo PostgreSQL](reports/backup.json) — El script se ejecuta directamente como función desde la prueba; CLI equivalente documentado. |
| BAK-002 | PASS | Integración real PostgreSQL/pg_dump/pg_restore | [Restauración en base aislada nueva](reports/backup.json) — Nombre de destino generado internamente, sin posibilidad de sobrescribir origen; copias retenidas. |
| BAK-003 | PASS | Integración real PostgreSQL/pg_dump/pg_restore | [Integridad de datos sintéticos](reports/backup.json) — Conteos y hashes por tabla coinciden, incluye eventos sintéticos. |
| BAK-004 | PASS | Integración real PostgreSQL/pg_dump/pg_restore | [Preservación del origen](reports/backup.json) — Snapshot original antes y después coincide; no se borran DB de restauración ni volúmenes. |
| DOC-001 | PASS | Revisión documental | [Alcance funcional M00–M10 completo](docs/00-project-overview.md) — Funciones futuras documentadas, no implementadas. |
| DOC-002 | PASS | Revisión documental | [Arquitectura y modelo conceptual](docs/00-project-overview.md) — Resultado ejecutado; ver evidencia enlazada. |
| DOC-003 | PASS | Revisión documental | [Decisiones aprobadas y propuestas separadas](docs/00-project-overview.md) — Resultado ejecutado; ver evidencia enlazada. |
| DOC-004 | PASS | Revisión documental | [Registro de riesgos con responsables/fase/residual](docs/00-project-overview.md) — R01–R24 más R25; riesgo no cerrado solo por documentación. |
| DOC-005 | PASS | Revisión documental | [Criterios e IDs trazables](docs/00-project-overview.md) — Resultado ejecutado; ver evidencia enlazada. |
| DOC-006 | PASS | Revisión documental | [Instrucciones reproducibles](docs/00-project-overview.md) — Arranque y validaciones locales ejecutados; Docker/Ubuntu con límites explícitos. |
| DOC-007 | PASS | Revisión documental | [Roadmap con gates de aprobación](docs/00-project-overview.md) — Resultado ejecutado; ver evidencia enlazada. |
| DOC-008 | PASS | Revisión documental | [Reglas permanentes en AGENTS.md](docs/00-project-overview.md) — Resultado ejecutado; ver evidencia enlazada. |

Las 8 verificaciones adicionales pendientes se detallan en el JSON; no se confunden con las pruebas automatizadas ejecutadas.

## 20. Riesgos nuevos o modificados

R07/R20: evidencia real de auditoría/persistencia/restore; siguen abiertos por privilegios de operador y host único. R14: automatización aprobada, revisión humana pendiente. R15/R16: fallos reales de proveedor/red Windows corregidos localmente; Docker/Ubuntu pendientes. R17: secretos locales excluidos y fuentes revisadas, sin protección contra operador del host. R23: auditorías sin hallazgos, imágenes/SO y actualizaciones pendientes. R24: alcance limitado a F0.

R25 agregado: Ruff inicialmente recorrió la caché uv al no existir repositorio Git; se corrigieron exclusiones explícitas y se reinstalaron todas las dependencias desde una caché nueva y copia independiente. No se conservaron modificaciones de terceros en las fuentes entregadas. No se cerró ningún riesgo solo por documentarlo.

## 21. Decisiones pendientes de aprobación

DEC-007 lectura/consulta; DEC-008 snapshot de todas las vinculaciones; DEC-009 representantes de persona moral; DEC-010 catálogo maestro; DEC-011 tratamiento ordinario de revocados. También: límite temporal exacto/carrera de cierre, estados cancelables, audiencias, retención, custodios, RPO/RTO y recursos oficiales. No bloquean F0; sí condicionan sus fases dependientes. Registro completo en [17-decision-register.md](docs/17-decision-register.md).

## 22. Desviaciones y correcciones

- Proveedor Compose local y wrapper en lugar del proveedor Docker fallido, con redes internas adicionales por evidencia del host.
- Apps web de desarrollo usan runserver/http.server no root; no son servidores productivos. No se agregó WSGI de producción sin despliegue autorizado.
- HTMX preparado arquitectónicamente sin instalarlo porque no hay interacción que lo requiera en F0.1.
- Catálogo institucional no tiene tabla operativa aún; `institution.json` configura identidad y los UUID institucionales de auditoría son referencias opcionales. No se promete aislamiento multi-tenant.
- PostgreSQL pasó de imagen preliminar 17.7 a 17.12 antes de validaciones finales, conservando volumen.
- Se corrigieron importación circular DRF, reflujo de texto, tipo de `REQUIRED_FIELDS` y permiso SELECT para comprobación de migraciones. Los intentos fallidos iniciales no se presentan como PASS; resultados finales se obtuvieron tras correcciones.

## 23. Bloqueos y limitaciones

Sin bloqueo crítico de uso **local sintético**. Sin motor Docker; sin revisión humana/lectores/táctil; Ubuntu host no probado. Fuera de alcance: MFA/roles/negocio, pentest, revisión legal, hardening productivo, scans OCI, respaldo offsite y marca oficial. Se requirieron permisos de red/loopback del sandbox para descargar dependencias y operar servicios; no se cambió la configuración global.

## 24. Estado al finalizar

Los tres servicios del proyecto quedaron **detenidos y sus contenedores retirados** mediante `uv run python scripts/compose.py down`, sin `-v`. Se conserva el volumen **astronexus-cmc_postgres-data**, con desarrollo sintético y **tres bases de restauración aisladas**; tres dumps locales en `backups/` permanecen excluidos de Git. Las imágenes locales y la máquina Podman quedan disponibles; no se apagó la máquina compartida. No quedó servidor preview propio activo. El sitio puede iniciarse con las instrucciones del README. Estado verificado con `podman ps -a` filtrado por proyecto y `podman volume ls` filtrado por nombre.

## 25. Reproducción

Seguir [README](README.md) y [entorno](docs/19-development-environment.md): uv sync locked, generar `.env`, levantar DB, migrar con rol separado, aplicar grants, build/up del wrapper, npm ci/build y pruebas. Para pytest completo se requiere Podman y DB de desarrollo sintética; genera una nueva restauración aislada retenida en cada ejecución. Un entorno vacío permite demostrar migraciones desde cero sin tocar volúmenes previos.

La validación de producción requiere `DJANGO_CSRF_TRUSTED_ORIGINS=https://synthetic.example.invalid` y `DATABASE_SSL_ROOT_CERT=synthetic-ca.pem` solo como valores de comprobación, no certificados de operación. Los lockfiles son las fuentes de dependencias; no se usa requirements.txt ni instalación global.

## 26. Preparación para F0.2

Recomendación: **lista para revisión técnica de F0.0/F0.1**, con aceptación explícita de limitaciones y planificación de validaciones pendientes. F0.2 necesitará aprobación del responsable, recursos oficiales autorizados y contenido institucional/privacidad revisados. **F0.2 no se inició.** No continuar sin autorización explícita.
