# AstroNexus CMC — reglas permanentes

Producto de Astrogato Labs. Preservar la memoria institucional de CMC. Este sistema NO es un expediente clínico.

- Alcance actual autorizado: F2A–F2F (baseline F1.3, tickets, ciclos, evidencias privadas, portal, cierre automático, supervisión y Excel). F0.0/F0.1/F0.2/F1.1/F1.2/F1.3 aceptadas con reservas; preservar informes y evidencias. No iniciar F3 ni publicar o desplegar sin autorización explícita. Consultar `docs/16-delivery-roadmap.md`.
- Inspeccionar estado y cambios del directorio antes de editar. Preservar trabajo existente; justificar sustituciones. No inspeccionar ni modificar otros proyectos. No efectuar operaciones destructivas, publicar ni desplegar sin autorización.
- Monolito modular, REST `/api/v1/`, PostgreSQL real, Python 3.14/Django 5.2 LTS, uv y npm con lockfiles. No sustituir PostgreSQL por SQLite en integración. No instalar herramientas globales.
- Código e identificadores en inglés; interfaz y documentación en español de México. UTF-8, `pathlib`, timestamps UTC y presentación `America/Mexico_City`.
- Denegar por defecto y autorizar en servidor. Separar UUID, correo, roles y relaciones institucionales. Administrar cuentas no concede acceso al negocio. No agregar registro público ni panel Django para usuarios finales.
- Separar roles de migración y operación. Nunca imprimir secretos, cookies, tokens, datos clínicos o contenido de documentos en logs/reportes. `.env`, respaldos y cachés se excluyen de distribución. Datos de prueba exclusivamente sintéticos.
- Auditoría de solo adición. Cambiar su esquema requiere migración y pruebas directas PostgreSQL; no retirar controles para facilitar pruebas. No afirmar inviolabilidad frente a operadores privilegiados.
- WCAG 2.2 AA como objetivo: HTML semántico, teclado, foco visible, salto, etiquetas, errores asociados, reflujo, contraste y movimiento reducido. Tokens institucionales configurables, sin inventar logotipo CMC. Axe no sustituye pruebas humanas.
- No incorporar librerías de fases futuras (Celery, Redis, S3, HTMX sin una interacción necesaria, IA, Flutter). No enviar correos reales ni invocar servicios de IA de la aplicación.
- Ejecutar `uv sync --locked`, `uv run pytest`, Ruff, mypy, checks Django/migraciones, build Astro, Compose, Playwright/axe y auditorías pertinentes. No desactivar reglas para aprobar. Cobertura objetivo ≥90% del Python propio con exclusiones justificadas.
- Excluir siempre `.cache`, `.venv`, `node_modules` y artefactos generados del análisis de código propio. No editar dependencias instaladas.
- Usar el proveedor Compose local documentado. No `down -v`, `volume rm`, `system prune`, restauraciones sobre origen ni contenedores privilegiados. Detener únicamente servicios de este proyecto.
- Pruebas acumulativas. Cada criterio conserva ID, estado PASS/FAIL/BLOCKED/NOT RUN/NOT APPLICABLE, comando y evidencia. Una preparación, revisión documental o simulación no es una validación ejecutada.
- Mantener documentación, riesgos, ADR, trazabilidad e informe. Reportar limitaciones y no iniciar automáticamente la siguiente fase.
- DEC-001–047 ratificadas. DEC-033–047 rigen F2; el control de acceso físico sigue fuera de alcance. Evidencias nuevas en `reports/F2/`; proteger todos los resultados, reports y outputs anteriores. API habilitada únicamente por permisos definitivos probados; sin registro público, correos reales ni usuarios reales nuevos. Contraseñas 12–20 ASCII según DEC-017; máximo cuatro nombramientos administrativos y tres habilitaciones por institución, con vigencia y MFA. Estos límites no se trasladan al comité ni conceden permisos de tickets al rol técnico.

- Reproducción histórica de identidad: docs/37-local-identity-operations.md. Cada ejecución F2 usa reports/F2/runs/ y outputs/F2/runs/ únicos. No sobrescribir evidencias fallidas; aceptación humana F1.3 separada, sin transferirla a F2. Sin baseline-f2 antes de aceptación explícita.
- Tickets: UUID/folio permanentes, ciclos R0/Rn sin límite artificial, transición/auditoría atómicas, notas internas restringidas, cierre a cinco días naturales de México y frontera estricta. Evidencias reales bloqueadas sin escáner efectivo; solo sintéticas controladas en demo local. No activar tareas programadas persistentes, no importar tickets ni iniciar F3.
