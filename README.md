# AstroNexus CMC

Fundamentos F0.0/F0.1 de **Astrogato Labs** para Capital Medical Center, CDMX. Conecta personas. Organiza espacios. Preserva la historia.

Demostración **local**, sin registro, correos reales, archivos clínicos, IA ni operación institucional. El alcance completo está en [docs/01-functional-scope.md](docs/01-functional-scope.md); resultados y limitaciones en [results-F0.0-F0.1.md](results-F0.0-F0.1.md).

## Inicio en PowerShell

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

No iniciar F0.2 sin revisión y autorización explícita.
