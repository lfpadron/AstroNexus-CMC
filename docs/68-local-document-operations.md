# Operación local de F3

Ejecutar PowerShell desde la raíz del proyecto. Solo demostraciones sintéticas, servidor enlazado a loopback y bases aisladas. Los comandos de preparación conservan las bases, archivos y claves anteriores. No ejecutar migraciones F3 sobre el catálogo original ni la demostración F2 aceptada.

```powershell
$machineState = podman machine inspect astrogatolabs --format '{{.State}}'
if ($LASTEXITCODE -ne 0) { throw 'No se pudo inspeccionar la máquina existente.' }
if ($machineState.Trim() -eq 'stopped') { podman machine start astrogatolabs }
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python scripts/compose.py up -d db
uv run python -m scripts.antimalware update
uv run python -m scripts.antimalware start
uv run python -m scripts.antimalware status
```

El guardián de recursos puede devolver BLOCKED; no insistir ni reducir sus límites para aprobar. No se deben habilitar archivos reales mientras motor, firmas y pruebas reales estén pendientes. La actualización de firmas es manual. No crear otra máquina Podman ni modificar configuraciones globales por un error de conexión.

Con el servidor F2 detenido, los siete ejemplos PDF sintéticos incluidos en `outputs/F3/assets/` se verifican contra su manifiesto de hashes al preparar la demostración:

```powershell
uv run python tests/prepare_document_demo.py
uv run python tests/run_document_demo.py
```

Abrir `http://127.0.0.1:8001/portal/login/`. La preparación copia F2 a una base nueva, migra la copia y agrega documentos; el origen permanece intacto. El servidor usa el rol limitado de operación. Detenerlo con Ctrl+C antes de copiar, respaldar o preparar otra demostración.

`.cache/f3-active-demo.json` identifica la carpeta privada. Para revisar las credenciales sintéticas localmente, abrir el archivo en un editor:

```powershell
$demo = Get-Content .cache/f3-active-demo.json -Raw | ConvertFrom-Json
notepad (Join-Path $demo.directory 'browser-document-fixture.json')
```

También puedes abrir `show-demo-users.bat` con doble clic o ejecutar `./show-demo-users.bat` desde PowerShell. Genera un CSV privado con las columnas Usuario demo, Correo, Contraseña, Roles iniciales, MFA / token y Notas. Incluye los casos de suspensión, activación y suplencia. La consola indica la ruta del archivo dentro de `.cache/demo-credentials/`, excluido de Git y con permisos privados; cada ejecución crea un archivo nuevo con fecha UTC y un identificador. Usa UTF-8 con BOM y el separador regional de Windows para abrirlo en Excel con acentos correctos y columnas separadas. No exporta semillas MFA ni enlaces de invitación.

Lee únicamente la demo F3 privada indicada por la referencia actual; requiere `.venv`, pero no Podman ni el servidor. La ventana espera una tecla al terminar; `./show-demo-users.bat --no-pause` omite esa espera. No modifica cuentas. Son los datos de preparación: los cambios posteriores en el portal no se reflejan en este archivo y las habilitaciones administrativas siguen sujetas a su vigencia. Para conservar la consulta en pantalla, ejecutar `uv run python scripts/show_demo_users.py` sin `--csv`.

No imprimir las credenciales en logs ni copiarlas a informes o commits; el CSV está previsto para pruebas locales privadas. Los roles de ejemplo son owner, manager, supervisor, publisher, coordinator y multiple; las habilitaciones administrativas tienen vigencia y suplencias. No confundir contraseña con un código MFA temporal. La semilla MFA sintética se conserva únicamente en el archivo JSON privado de la demo y sirve para generar un código temporal con un autenticador local.

Para comandos manuales sobre la demostración, seleccionar primero su base y rutas, sin copiar valores secretos a la consola:

```powershell
$demo = Get-Content .cache/f3-active-demo.json -Raw | ConvertFrom-Json
$env:DATABASE_NAME = $demo.database
$env:IDENTITY_PRIVATE_ROOT = Join-Path $demo.directory 'private'
$env:IDENTITY_KEY_FILE = Join-Path $demo.directory 'key/primary.key'
$fixture = Get-Content (Join-Path $demo.directory 'browser-document-fixture.json') -Raw | ConvertFrom-Json
$env:DOCUMENTS_SYNTHETIC_FILES = '1'
$env:DOCUMENTS_SYNTHETIC_HASHES = $fixture.documents.synthetic_hashes -join ','
uv run python backend/manage.py publish_scheduled_documents --limit 100
uv run python backend/manage.py publish_scheduled_documents --limit 100 --apply --confirm
uv run python backend/manage.py reconcile_document_storage
```

La programación solo ejecuta las fechas ya vencidas y revalida el publicador; preparar un caso futuro no demuestra que se haya publicado. Para reconstruir búsqueda, usar los UUID de institución y custodio documentados en la referencia privada, sin reemplazarlos por el administrador técnico:

```powershell
$institution = $fixture.institution_id
$custodian = $fixture.users.coordinator.id
uv run python backend/manage.py rebuild_document_search --institution $institution --actor $custodian --limit 100
uv run python backend/manage.py rebuild_document_search --institution $institution --actor $custodian --limit 100 --apply --confirm
```

Para ejecutar los recorridos automáticos desde otra consola, detener antes el servidor manual del puerto 8001:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.cache/ms-playwright'
Push-Location frontend/public-site
npx playwright test --config playwright.documents.config.ts
Pop-Location
```

Los recorridos usan los archivos sintéticos incluidos: lista, búsqueda, pendientes, entrega, confirmación explícita, historia, periodos, reportes, audiencia, archivo rechazado, aprobación separada, programación y denegación al administrador técnico. Modifican únicamente su demostración. La aprobación del borrador de ejemplo es de un solo uso: preparar una nueva copia para repetir todo el recorrido. La confirmación de un representante está atribuida a `multiple`; el cambio de titularidad conserva la confirmación histórica de `owner` y deja pendiente al nuevo titular `multiple`.

Medición y recuperación crean destinos aislados:

```powershell
uv run python tests/measure_document_demo.py
uv run python tests/restore_document_demo.py
```

La medición puede interrumpir la carga al faltar margen de memoria y debe conservar ese resultado. Se puede retomar una referencia de carga mediante `--reference RUTA_A_REFERENCE_JSON`; no se aceptan referencias fuera de `.cache/document-load/`. No atribuir las filas sintéticas cargadas en lote a solicitudes HTTP reales.

Al terminar, detener el servidor con Ctrl+C y únicamente los servicios del proyecto:

```powershell
uv run python -m scripts.antimalware stop
uv run python scripts/compose.py stop
```

No usar down -v, volume rm, system prune ni detener la máquina compartida. No se instala un servicio de Windows ni una tarea programada. El informe de cierre registra qué servicios quedaron realmente detenidos.
