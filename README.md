# AstroNexus CMC

Portal institucional F0.2 y fundamentos F0.0/F0.1 de **Astrogato Labs** para Capital Medical Center, CDMX. Conecta personas. Organiza espacios. Preserva la historia.

Demostración **local**, sin registro, correos reales, archivos clínicos, IA ni operación institucional. F0.2 está lista para revisión, con recursos oficiales y validaciones humanas pendientes. Resultados actuales: [results-F0.2.md](results-F0.2.md). El [informe histórico F0.0/F0.1](results-F0.0-F0.1.md) conserva su estado WARNING y sus bytes originales.

## Visualizar solamente el portal público

Desde la raíz del repositorio, con Node 24 y npm 11:

```powershell
npm.cmd --prefix frontend/public-site ci
npm.cmd --prefix frontend/public-site run build
npm.cmd --prefix frontend/public-site run preview -- --host 127.0.0.1 --port 4321
```

Abrir <http://127.0.0.1:4321/>. No requiere Django, PostgreSQL ni `.env`. Detener con Ctrl+C. Rutas: `/`, `/acceso/`, `/aviso-de-privacidad/` y 404 personalizada. Ambos accesos conducen a una página de preparación sin formularios.

Personalización: [guía de contenido](docs/23-institutional-content-guide.md). Arquitectura, seguridad y pruebas: [portal institucional](docs/22-institutional-website.md). La modalidad PUBLICATION falla mientras no se satisfagan sus requisitos; ningún comando de este proyecto despliega el sitio.

Para ejecutar Playwright, detener primero los servicios del proyecto y cualquier preview en el puerto 4321. Las pruebas comprueban también que 8000 y 55432 estén cerrados:

```powershell
uv run python scripts/compose.py down
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.cache/ms-playwright'
npm.cmd --prefix frontend/public-site run test:unit
npm.cmd --prefix frontend/public-site run test:e2e
```

Si Chromium no está instalado en la caché local, ejecutar desde `frontend/public-site`: `npx.cmd playwright install chromium`, conservando la variable absoluta anterior. No es una instalación global. Las nuevas evidencias se guardan en `reports/F0.2/`.

## Fundamentos Django/PostgreSQL en PowerShell

Requisitos: Python 3.14, uv, Node 24, npm 11 y una máquina Podman rootless activa. No instalar globalmente desde estos scripts.

```powershell
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python scripts/init_env.py
uv run python scripts/compose.py up -d db
uv run python backend/manage.py migrate --settings=config.settings.migration
uv run python scripts/grant_runtime.py
uv run python scripts/compose.py up -d --build
```

Demostración Astro: <http://127.0.0.1:4321>. Base Django: <http://127.0.0.1:8000>. PostgreSQL solo en loopback: puerto 55432. Los contenedores web son exclusivamente de desarrollo.

`scripts/compose.py` selecciona `podman-compose` instalado por uv y oculta secretos en la salida; evita el canal de Windows ausente del proveedor Docker Compose detectado. No modifica preferencias del sistema. Variables, alternativa Docker, Bash, arranque sin contenedores web y validaciones en [docs/19-development-environment.md](docs/19-development-environment.md).

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run python backend/manage.py check
uv run python backend/manage.py makemigrations --check --dry-run
uv run python scripts/compose.py down
```

La detención conserva el volumen. Nunca agregar `-v`. Respaldos y restauración aislada: [docs/20-backup-and-recovery.md](docs/20-backup-and-recovery.md). Las verificaciones de red requieren permiso local del entorno de ejecución.

## Mapa

- `backend/`: Django, identidad permanente y auditoría mínima.
- `frontend/public-site/`: Astro estático y pruebas Playwright/axe.
- `institution.json`: configuración institucional compartida; sin secretos.
- `infrastructure/`: contenedores y bootstrap PostgreSQL.
- `scripts/`, `tests/`: operación local y validaciones.
- `docs/`, `reports/`: línea base, decisiones y evidencia.

F0.0/F0.1 aceptadas con reservas; etiqueta local `baseline-f0.1`. DEC-007 a DEC-011 ratificadas documentalmente. No iniciar F1.1 ni publicar sin revisión y autorización explícita. No existe etiqueta de aprobación de F0.2 ni remoto Git.
