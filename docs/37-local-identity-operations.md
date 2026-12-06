# Operación local de F1.2

Ejecutar desde la raíz con PowerShell. No publicar ni iniciar F1.3. La base normal conserva el catálogo del responsable; la demostración de identidad usa una base distinta. No compartir contraseñas, QR, enlaces de activación ni archivos privados.

## Arranque cotidiano después de cerrar o reiniciar la laptop

Si Compose muestra «Cannot connect to Podman» y «connection refused» en 127.0.0.1, comprobar primero la máquina existente:

```powershell
podman machine inspect astrogatolabs --format '{{.State}}'
```

Si responde stopped, ejecutar `podman machine start astrogatolabs` y esperar a que termine. Si responde running, no repetir el arranque. Después, desde la raíz del proyecto:

```powershell
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python scripts/compose.py up -d --no-build
```

Abrir http://127.0.0.1:8000/portal/login/ . Este arranque reutiliza la configuración y los volúmenes existentes. Un rechazo de conexión al socket de Podman sucede antes de que Compose pueda iniciar el portal; no requiere recrear la máquina, inicializar otra base ni repetir migraciones.

## Preparación inicial y servicios

```powershell
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python scripts/compose.py up -d db
uv run python backend/manage.py migrate --settings=config.settings.migration
uv run python scripts/grant_runtime.py
uv run python backend/manage.py init_identity_key --confirm
uv run python scripts/compose.py build
uv run python scripts/compose.py up -d --no-build
```

Si la máquina existente está detenida, iniciar `podman machine start astrogatolabs`. No crear otra máquina ni cambiar a rootful. En este equipo falla el reenvío de API Docker de Windows, pero el cliente Podman funciona. El proveedor Compose local tiene una corrección documentada para rutas Windows: utilizar `build` sin nombres de servicio, o `up -d --build`, a través de scripts/compose.py.

Sitio público: http://127.0.0.1:4321/ . Portal: http://127.0.0.1:8000/portal/login/ . PostgreSQL: 127.0.0.1:55432. Las imágenes son de desarrollo; runserver y el servidor estático no constituyen despliegue productivo. No abrir el backend privado a LAN ni usar HTTP para cuentas reales.

Para enlazar una revisión pública al portal local:

```powershell
$env:PORTAL_LOCAL_URL = 'http://127.0.0.1:8000/portal/login/'
npm.cmd --prefix frontend/public-site run build
Remove-Item Env:PORTAL_LOCAL_URL
```

Omitir esa variable conserva la página pública de acceso en preparación y las pruebas históricas. La opción local falla deliberadamente en PUBLICATION. El build no despliega.

## Demostración aislada y reproducible

```powershell
$env:PORTAL_ORIGIN = 'http://127.0.0.1:8001'
uv run python tests/prepare_identity_demo.py
uv run python tests/run_identity_demo.py
```

El primer comando exige una base nueva f12_demo_, crea solo datos sintéticos y genera credenciales aleatorias privadas. Conserva cada preparación anterior. El segundo sirve la referencia más reciente en http://127.0.0.1:8001/portal/login/ y utiliza el rol limitado de operación. `.cache/f12-active-demo.json` identifica la base y carpeta; el archivo privado browser-fixture.json de esa carpeta contiene exclusivamente credenciales de prueba. No copiarlo a informes, Git ni mensajería. Detener el servidor con Ctrl+C. No convertir estas cuentas en cuentas operativas.

La fixture contiene médico, propietario, personal, responsable, comité, publicador, varios roles, suspendido, invitación vencida, otra institución y cuatro administradores nombrados, tres habilitados y una suplencia futura. Las pruebas de navegador consumen invitaciones y modifican el catálogo sintético; para repetirlas completas, preparar una nueva base, sin borrar la anterior.

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.cache/ms-playwright'
Push-Location frontend/public-site
npx.cmd playwright test --config playwright.identity.config.ts
Pop-Location
```

Las pruebas anteriores del sitio público y del catálogo de demostración requieren primero detener los servicios de este proyecto y liberar 4321/8000; no detener otros proyectos. Ejecutar sus dos configuraciones Playwright y después reactivar únicamente db para la suite Python y F1.2. Todos los informes nuevos tienen una carpeta de ejecución única.

## Bootstrap y buzón local

La preparación anterior crea un administrador sintético inicial mediante bootstrap, activación y MFA. PORTAL_ORIGIN debe estar definido antes de preparar la demostración para que los enlaces capturados apunten al servidor 8001. Para recorrer manualmente el bootstrap en otra institución de esa misma base sintética, abrir una segunda consola y seleccionar explícitamente su contexto:

```powershell
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
$demo = Get-Content .cache/f12-active-demo.json -Raw | ConvertFrom-Json
$env:DATABASE_NAME = $demo.database
$env:IDENTITY_PRIVATE_ROOT = Join-Path $demo.directory 'private'
$env:IDENTITY_KEY_FILE = Join-Path $demo.directory 'key/primary.key'
$env:PORTAL_ORIGIN = 'http://127.0.0.1:8001'
uv run python backend/manage.py create_real_estate --kind institution --code SYN-MANUAL --name 'Institución sintética manual' --confirm
```

Usar el UUID institucional devuelto para el bootstrap descrito abajo, nunca el del catálogo original. Este procedimiento manual queda disponible para revisión; no se ejecutó contra personas reales.

En una institución sintética sin nombramientos, el comando `bootstrap_administrator --institution UUID --email persona@example.test --confirm` emite la primera invitación. Se usa mediante `uv run python backend/manage.py ...` con la base y rutas privadas de esa demostración. --resend reenvía únicamente ese primer bootstrap todavía pendiente. No se ejecutó contra personas reales.

`local_mailbox` lista UUID, fecha, tipo y estado sin contenido. `local_mailbox --open UUID` abre una vista local privada sin imprimir el token. Los UUID de invitación y de entrega son distintos. Con Compose, las capturas están en el volumen identity-private: para revisión interactiva se recomienda la demostración con servidor host, cuyas rutas privadas son accesibles al responsable. El comando no envía correos reales.

Activar mediante el enlace, elegir contraseña DEC-017, completar perfil y confirmar TOTP. Guardar códigos de recuperación por un canal privado elegido por el responsable; nunca en evidencia. Invitar personas desde Invitaciones. Para vacaciones: nombrar al suplente, verificar cuenta/rol/MFA y vigencias, abrir Programar vacaciones y suplencia, seleccionar periodo y nombramiento, indicar inicio/regreso/motivo y confirmar. El servidor rechaza conflictos y huecos.

La emergencia técnica utiliza `recover_administrator --institution UUID --user UUID --reason "Motivo institucional sin datos sensibles" --confirm --settings=config.settings.migration`. Solo admite escenarios sintéticos vigentes, no prolonga periodos, queda auditada y exige restablecer contraseña y MFA. No es un acceso alternativo al portal ni una solución automática para una institución sin cobertura válida.

## Validación y detención

Para consultar el buzón en la segunda consola anterior: `uv run python backend/manage.py local_mailbox`; elegir el UUID de entrega y ejecutar `uv run python backend/manage.py local_mailbox --open UUID`. Mantener esa consola limitada a la demostración y cerrarla al finalizar para no reutilizar sus variables contra otro destino.

Ejecutar `uv run pytest`, `uv run ruff check backend scripts infrastructure tests`, `uv run ruff format --check backend scripts infrastructure tests`, `uv run mypy backend scripts infrastructure`, checks Django y migraciones, build/test Node, Playwright, `tests/measure_identity_demo.py` y `tests/restore_identity_demo.py`. Las mediciones y restauraciones operan únicamente sobre la referencia sintética. Los informes conservan fallos previos.

Al terminar: `uv run python scripts/compose.py stop`. Conservar volúmenes, claves, todos los dumps y todas las bases de restauración. No detener la máquina Podman compartida. No usar down -v, prune ni limpieza de respaldos. La limpieza de cargas temporales está documentada en 36 y no autoriza retirar evidencia histórica.
