# Operación local F2 en PowerShell

Ejecutar desde la raíz del repositorio. F2 está autorizada por el mandato del responsable; las restricciones de fase de las guías históricas conservan su contexto anterior. No iniciar F3, publicar ni crear `baseline-f2`.

```powershell
podman machine inspect astrogatolabs --format '{{.State}}'
# Solo si está detenida:
podman machine start astrogatolabs
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python scripts/compose.py up -d db
```

## Demostración

La preparación clona la base sintética aceptada indicada por `.cache/f13-active-demo.json`. Esa fuente debe estar sin conexiones activas; detener su servidor de demostración con Ctrl+C. No se terminan conexiones de otros proyectos. Se conserva la fuente, los dumps, claves y archivos anteriores. La nueva copia mantiene la clave sintética necesaria para leer su historial cifrado; no representa custodia independiente.

```powershell
uv run python tests/prepare_ticket_demo.py
uv run python tests/run_ticket_demo.py
```

Abrir [portal sintético](http://127.0.0.1:8001/portal/login/). El archivo privado `browser-ticket-fixture.json`, dentro del directorio señalado por `.cache/f2-active-demo.json`, contiene las cuentas sintéticas. Abrirlo localmente en un editor; no copiarlo a Git ni a informes. Los perfiles `owner`, `staff`, `manager`, `receiver`, `coordinator`, `supervisor`, `committee` y `admin` tienen funciones distintas. Los códigos MFA son temporales, no una contraseña fija. La preparación no envía correos reales.

Como `owner`, crear un ticket general y conservar su folio. Como `staff`, abrir la bandeja del área, tomarlo, agregar avance y solicitar información. Como `owner`, responder. Como `staff`, concluir expresamente la solicitud. Como `manager`, registrar solución. Como `owner`, rechazarla para crear R1; repetir resolución y rechazo para R2; registrar la solución final y aceptarla. El mismo folio conserva tres ciclos. Los estados y operaciones disponibles cambian según el perfil.

La demostración incluye cierres históricos calculados con reloj de aplicación controlado, sin esperar cinco días ni alterar el reloj del equipo. Para ejecutar comandos contra la copia sintética en otra terminal:

```powershell
$demo = Get-Content .cache/f2-active-demo.json -Raw | ConvertFrom-Json
$env:DATABASE_NAME = $demo.database
$env:IDENTITY_PRIVATE_ROOT = Join-Path $demo.directory 'private'
$env:IDENTITY_KEY_FILE = Join-Path $demo.directory 'key/primary.key'
uv run python backend/manage.py close_expired_tickets --dry-run --limit 100
uv run python backend/manage.py close_expired_tickets --apply --confirm --limit 100
uv run python backend/manage.py refresh_ticket_reminders --dry-run
uv run python backend/manage.py reconcile_ticket_evidence --dry-run
```

Los tickets históricos ya cerrados producen una segunda ejecución sin cierres adicionales. `supervisor` o un comité vigente pueden abrir Supervisión y Exportación. Revisar las tres hojas, filtrar rebotes y comparar tickets únicos con filas por ciclo. La administración técnica por sí sola no puede consultar tickets. La revocación de una facultad representativa impide actuar después, conservando el historial visible al creador; las carreras se reproducen con las pruebas de concurrencia.

## Validaciones

```powershell
$env:TEST_DATABASE_NAME = 'test_f2_' + [guid]::NewGuid().ToString('N')
uv run pytest --reuse-db
uv run ruff check backend scripts infrastructure tests
uv run ruff format --check backend scripts infrastructure tests
uv run mypy backend scripts infrastructure
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.cache/ms-playwright'
Push-Location frontend/public-site
npm.cmd ci
npm.cmd run test:unit
npm.cmd run build
npm.cmd exec playwright test -- --config=playwright.tickets.config.ts
Pop-Location
uv run python tests/restore_ticket_demo.py
```

No repetir suites destructivas de cuentas sobre la demostración aceptada. Las carreras conservan datos comprometidos en bases de prueba; una regresión completa posterior usa un nombre nuevo. Cada ejecución conserva evidencias únicas en `reports/F2/runs/` y `outputs/F2/runs/`. El resultado de una preparación no sustituye una validación.

## Detención

Detener el servidor de demostración con Ctrl+C. Ejecutar `uv run python scripts/compose.py stop` para los servicios de este proyecto. Conservar la máquina Podman compartida, bases, volúmenes, respaldos, claves y archivos privados. No usar `down -v`, `volume rm`, `prune` ni restaurar sobre la fuente.
