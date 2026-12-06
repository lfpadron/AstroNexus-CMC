# AstroNexus CMC — reglas permanentes

Producto de Astrogato Labs. Preservar la memoria institucional de CMC. Este sistema NO es un expediente clínico.

- Alcance actual autorizado: F1.2A–E (baseline F1.1, identidad, autenticación, MFA, autorización, sesiones, administración temporal y portal privado). F0.0/F0.1/F0.2/F1.1 aceptadas con reservas; preservar informes y evidencias. No iniciar F1.3 ni publicar o desplegar sin autorización explícita. Consultar `docs/16-delivery-roadmap.md`.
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
- DEC-001–024 ratificadas. DEC-017–024 rigen F1.2; titularidad, ocupación, representación y control de acceso físico siguen fuera de alcance. Evidencias nuevas en `reports/F1.2/`; proteger todos los resultados, reports y outputs anteriores. API habilitada únicamente por permisos definitivos probados; sin registro público, correos reales ni usuarios reales nuevos. Contraseñas 12–20 ASCII según DEC-017; máximo cuatro nombramientos y tres habilitaciones por institución, con vigencia y MFA.

- Reproducción F1.2: docs/37-local-identity-operations.md. Cada ejecución usa reports/F1.2/runs/ y outputs/F1.2/runs/ únicos. No sobrescribir evidencias fallidas; la revisión humana F1.2 se registra por separado.
