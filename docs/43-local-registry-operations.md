# Operación local y demostración F1.3

Ejecutar desde la raíz del repositorio con PowerShell. Esta guía amplía la operación de identidad de `37-local-identity-operations.md`; sus restricciones históricas de fase no sustituyen la autorización F1.3. No iniciar F2 ni publicar. Este sistema no es un expediente clínico.

## Arranque habitual

```powershell
podman machine inspect astrogatolabs --format '{{.State}}'
# Solo si está detenida:
podman machine start astrogatolabs
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python scripts/compose.py up -d --no-build
```

Portal local: http://127.0.0.1:8000/portal/login/ . Sitio público: http://127.0.0.1:4321/ . PostgreSQL se limita a 127.0.0.1:55432. La base original conserva su catálogo; no cargar allí ejemplos sintéticos. El error de conexión a Podman después de reiniciar la laptop requiere iniciar su máquina existente, no crear otra ni recrear volúmenes.

La primera aplicación del candidato requiere respaldo verificado, migración con el rol propietario y grants del rol ordinario. No repetir estas operaciones como solución genérica a un problema de arranque:

```powershell
uv run python scripts/backup_restore.py
uv run python backend/manage.py migrate --settings=config.settings.migration
uv run python scripts/grant_runtime.py
uv run python scripts/compose.py build
uv run python scripts/compose.py up -d --no-build
# Si el contenedor existente sigue usando la imagen anterior:
uv run python scripts/compose.py up -d --no-build --force-recreate --no-deps backend
```

El proveedor Compose local documentado requiere `build` sin nombres de servicio para resolver rutas Windows correctamente. El backend usa conexiones sin persistencia en desarrollo para evitar acumulación de conexiones ociosas de runserver. La clave privada existente se conserva; no reinicializarla.

## Demostración independiente

```powershell
$env:PORTAL_ORIGIN = 'http://127.0.0.1:8001'
uv run python tests/prepare_registry_demo.py
$env:ASTRONEXUS_DEMO_REFERENCE = '.cache/f13-active-demo.json'
uv run python tests/run_identity_demo.py
```

Abrir http://127.0.0.1:8001/portal/login/ . La preparación crea una base `f13_demo_<UUID>` nueva, una clave independiente y capturas locales de invitaciones. El puntero F1.2 anterior se conserva. Los datos siguen patrones deterministas con un instante de referencia registrado; UUID de persistencia, contraseñas y claves son nuevos en cada ejecución. No enviar correos reales ni compartir el archivo privado de credenciales de pruebas. Los informes solo contienen conteos, huellas y metadatos.

La demostración inicial contiene 400 personas, 30 personas morales, 250 consultorios nuevos más el de identidad, 300 titularidades iniciales, 60 representaciones y 450 ocupaciones iniciales. Se agregan casos históricos, futuros, un propietario ocupante y un consultorio inactivo. Hay perfiles médicos con varios consultorios, copropiedad, representantes distintos y otra institución sintética. Las pruebas de navegador pueden agregar un pequeño lote con referencias `WEB-` y el consultorio F1.2 de su prueba histórica; los informes identifican el instante de medición.

La preparación escribe las siete plantillas vacías y exportaciones sintéticas separadas en `outputs/F1.3/runs/<ejecución>/`. Su contexto corresponde únicamente a esa demostración. Para otra institución, descargar plantillas nuevas desde el portal; no sustituir UUID a mano para eludir validación.

## Recorrido administrativo

En Padrón, registrar una persona sin cuenta, consultar su UUID y después agregar titularidad u ocupación desde sus secciones. Una cuenta existente con perfil propio se reutiliza mediante selección explícita al registrar la persona. El vínculo de una persona sin cuenta con una cuenta sin perfil requiere confirmar identidad; no se fusionan perfiles existentes automáticamente.

En Importaciones y exportaciones, elegir Consultorios para el formato histórico o Integral para un lote con dependencias. Descargar, completar, simular, revisar y confirmar según `41-registry-excel.md`. El resultado no crea usuarios ni invitaciones. Si se requiere acceso, usar la invitación individual desde la persona, con correo disponible, identidad comprobada y roles ordinarios autorizados.

Para revisar varios consultorios, iniciar la cuenta sintética `owner` o `doctor` mediante el mecanismo privado de pruebas y abrir Mis consultorios. Las razones se agrupan por inmueble. Para probar revocación, identificar una representación y terminarla desde su formulario con motivo; volver a consultar como representante. Desaparece ese origen, pero cualquier titularidad u ocupación independiente vigente se conserva. El historial administrativo mantiene la relación terminada.

## Validación reproducible

Preparar una demostración nueva para una ronda completa de navegador. Repetir muchas veces sobre las mismas cuentas puede activar los límites normales de intentos; no deshabilitarlos ni limpiar sus contadores para aprobar.

```powershell
$env:TEST_DATABASE_NAME = 'test_f13_revision_local'
uv run pytest --reuse-db
uv run ruff check backend scripts infrastructure tests
uv run ruff format --check backend scripts infrastructure tests
uv run mypy backend scripts infrastructure
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.cache/ms-playwright'
$env:ASTRONEXUS_DEMO_REFERENCE = '.cache/f13-active-demo.json'
Set-Location frontend/public-site
npm.cmd run test:unit
npm.cmd exec playwright test -- --config=playwright.registry.config.ts
Set-Location ../..
uv run python tests/restore_registry_demo.py
# Regresión histórica de identidad con otra preparación limpia:
$env:ASTRONEXUS_DEMO_REFERENCE = '.cache/f13-identity-regression.json'
uv run python tests/prepare_identity_demo.py
Set-Location frontend/public-site
npm.cmd exec playwright test -- --config=playwright.identity.config.ts
Set-Location ../..
# Volver a la demostración inmobiliaria:
$env:ASTRONEXUS_DEMO_REFERENCE = '.cache/f13-active-demo.json'
```

La suite de catálogo usa su servidor sintético en 8000 y la pública su preview en 4321. Detener antes los contenedores de este proyecto que ocupen esos puertos. La suite pública verifica independencia de PostgreSQL; ejecutarla con Compose detenido. Cada comando conserva evidencias nuevas en `reports/F1.3/runs/`. Para una nueva regresión después de carreras comprometidas, usar otro nombre de base de prueba; no borrar las anteriores.

La cobertura de ramas se obtiene con `uv run pytest --reuse-db --cov-branch` en una base nueva y un directorio de evidencias nuevo; se reporta separada de la metodología histórica de líneas. Axe y emulación de teclado/reflujo no sustituyen lectura de pantalla, tacto, comprensión y aceptación humana.

## Detención y custodia

Detener el servidor de demostración con Ctrl+C y ejecutar `uv run python scripts/compose.py stop`. Conservar la máquina Podman compartida, volúmenes, bases, restauraciones, dumps y claves. No usar `down -v`, `volume rm` ni `system prune`. `tests/complete_registry_demo.py <base_sintética>` permite completar una preparación interrumpida que ya importó sus 400 personas; no sirve para bases originales ni sustituye una preparación nueva.
