# Entorno reproducible

Host detectado: Windows/PowerShell, Python 3.14.3, uv 0.11.15, Node 24.14.0, npm 11.9.0, Podman 6.1.4 rootless. Docker Compose 2.40.3 instalado, sin motor Docker disponible. Dependencias exactas: uv.lock/package-lock.json; versiones principales seleccionadas Django 5.2.20, DRF 3.18.3, psycopg 3.3.9, Astro 7.4.14, Playwright 1.65.2, axe 4.14.1. Ver resultados efectivos en informe.

[Django 5.2.8](https://docs.djangoproject.com/en/5.2/releases/5.2.8/) añadió Python 3.14. [DRF](https://www.django-rest-framework.org/community/release-notes/) incorporó soporte 3.14 en 3.17. [Astro](https://docs.astro.build/en/install-and-setup/) exige Node ≥22.23.4; el paquete 7.4.14 declara ese mínimo y el Node 24 instalado lo satisface. Lock/resolución e integración ejecutadas constituyen evidencia adicional; no se cambió la versión principal de Python. Imágenes con versiones explícitas; no son garantía de ausencia de CVE del SO.

## Variables

`.env.example` explica la plantilla; `scripts/init_env.py` crea secretos aleatorios solo en `.env` si no existe. No sobrescribe ni imprime sus valores.

| Variable | Función |
|---|---|
| DJANGO_SETTINGS_MODULE | development, test, migration o production |
| DJANGO_SECRET_KEY | Secreto aleatorio ≥50 caracteres, sin prefijo inseguro |
| DJANGO_ALLOWED_HOSTS | Lista explícita, sin wildcard |
| DATABASE_NAME/HOST/PORT | DB desarrollo; localhost:55432 en host, db:5432 en contenedor |
| DATABASE_USER/PASSWORD | Rol operativo sin DDL |
| DATABASE_MIGRATION_USER/PASSWORD | Rol migrador separado, CREATEDB solo para tests locales |
| TEST_DATABASE_NAME | Debe empezar `test_` y diferir de desarrollo |
| POSTGRES_PASSWORD | Bootstrap del servicio DB, no entregado a backend |
| BACKEND_PORT/PUBLIC_PORT | Puertos loopback; defaults 8000/4321 |
| DJANGO_CSRF_TRUSTED_ORIGINS | Solo producción: HTTPS explícito |
| DATABASE_SSL_ROOT_CERT | Solo producción: CA para TLS verify-full |

## Podman y diferencias constatadas

El proveedor por defecto era Docker Compose. Podman inició pero no creó su named pipe de Windows; ese proveedor falló al conectarse. Se instaló `podman-compose==1.6.0` solo en `.venv`; `scripts/compose.py` lo selecciona por proceso y oculta secretos. No modificar configuración global ni arrancar máquinas de otros proyectos.

Equivalencias (seleccionar proveedor local primero):

```powershell
$env:PODMAN_COMPOSE_PROVIDER = Join-Path $PWD '.venv/Scripts/podman-compose.exe'
podman compose up -d
podman compose down
podman compose ps
```

Preferir `uv run python scripts/compose.py ...` por su salida saneada. Además, podman-compose 1.6 interpreta rutas absolutas de unidad Windows como URLs Git y omite `-f`: el wrapper construye mediante `podman build` con rutas relativas explícitas, después hace `up --no-build`. `uv run python scripts/compose.py build` y `up -d --build` incorporan esta corrección sin editar dependencias. Los comandos directos `podman compose up -d` son válidos cuando las imágenes ya están construidas. Docker, cuando exista motor:

```bash
docker compose config --quiet
docker compose up -d --build
docker compose down
docker compose ps
```

Docker requiere su propia validación; compatibilidad sintáctica no es ejecución efectiva. Nunca eliminar volúmenes. DB interna con puerto solo loopback para tests host; backend/public UID 10001, sin capacidades y raíz de filesystem readonly. DB inicia según entrypoint oficial, proceso PostgreSQL no root; no privileged.

La red web también se define interna: no necesita salida a internet en F0.1 y evita un fallo `netavark/nftables` observado en la máquina WSL. Los puertos publicados siguen limitados a loopback. La base final usa PostgreSQL 17.12, parche estable de la rama 17 según la [política oficial](https://www.postgresql.org/support/versioning/); se verificó actualización menor preservando volumen desde la imagen preliminar 17.7.

## Arranque nativo de web y pruebas

Tras inicializar DB/migraciones como README:

```powershell
uv run python backend/manage.py runserver 127.0.0.1:8000
# Otra terminal, raíz del proyecto:
npm --prefix frontend/public-site ci
npm --prefix frontend/public-site run dev
```

Bash equivalente de configuración de proveedor/cache:

```bash
export UV_CACHE_DIR="$PWD/.cache/uv-pristine"
uv sync --locked
uv run python scripts/init_env.py
export PODMAN_COMPOSE_PROVIDER="$PWD/.venv/bin/podman-compose"
uv run python scripts/compose.py up -d db
uv run python backend/manage.py migrate --settings=config.settings.migration
uv run python scripts/grant_runtime.py
```

Calidad desde raíz: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy .`, `uv run python backend/manage.py check`, `uv run python backend/manage.py makemigrations --check --dry-run`. Integración requiere DB real. El rol test crea/elimina únicamente su DB test a través de pytest-django; no usar datos reales ahí.

Frontend: `npm --prefix frontend/public-site ci`, `npm --prefix frontend/public-site run build`; entrar en `frontend/public-site`, establecer `PLAYWRIGHT_BROWSERS_PATH` a `../../.cache/ms-playwright`, `npx playwright install chromium`, `npm run test:e2e`. En F0.2 detener antes Compose y cualquier preview: la suite comprueba independencia con 8000/55432 cerrados e inicia su propio servidor 4321. Desactivar telemetría con `ASTRO_TELEMETRY_DISABLED=1`. No instalación global. Guía actual: `22-institutional-website.md`.

Auditorías actuales: `uv run pip-audit --format json --output reports/F0.2/python-audit.json` y `npm --prefix frontend/public-site audit --json` (guardar nuevas salidas únicamente bajo `reports/F0.2/`). No sobrescribir reportes históricos de la raíz de reports. Solo dependencias de Python/JS, no auditoría legal ni escaneo de imágenes.


## Avance F1.2 — 6 de diciembre de 2026

La operación de identidad, claves separadas, buzón y demostración aislada se documenta en 37-local-identity-operations.md. Los servicios se detienen con scripts/compose.py stop conservando datos y claves.
