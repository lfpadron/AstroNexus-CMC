# AstroNexus CMC

## Preview 0.1 — demostración integral local

Abrir [control_tui.bat](control_tui.bat) para controlar la demo desde una TUI Textual:
Podman, construcción, encendido, navegador, apagado, CSV en Excel y respaldo.
Los botones se habilitan según el estado confirmado. La consulta se realiza cada 60 segundos en segundo plano, conservando los controles mientras consulta. Incluye direcciones Local y Network copiables. [Uso y límites](docs/71-preview-local-operations.md#control-textual).

La instancia persistente F3.1 se inicia con [start-astronexus.bat](start-astronexus.bat),
abre el portal público en `http://127.0.0.1:8080/` y comparte una sola autenticación.
Consultar las credenciales sintéticas mediante [show-demo-users.bat](show-demo-users.bat);
el CSV privado contiene contraseñas iniciales y notas de rol/MFA. Al terminar, ejecutar
[stop-astronexus.bat](stop-astronexus.bat). El inicio cotidiano conserva el trabajo realizado.

[Guía de operación](docs/71-preview-local-operations.md) ·
[Recorrido de 20 minutos](outputs/F3.1/demo-guide.md) ·
[Informe F3.1](results-F3.1.md).
HTTP por LAN está autorizado solo para pruebas sintéticas y se configura según la [guía de red](docs/71-preview-local-operations.md#lan-y-dispositivos). El antimalware real continúa bloqueado; usar únicamente datos y archivos sintéticos.
Las instrucciones siguientes conservan el contexto de los portales y fases anteriores.

Portal institucional F0.2 y fundamentos F0.0/F0.1 de **Astrogato Labs** para Capital Medical Center, CDMX. Conecta personas. Organiza espacios. Preserva la historia.

Demostración **local**, sin registro, correos reales, archivos clínicos, IA ni operación institucional. F0.2 está lista para revisión, con recursos oficiales y validaciones humanas pendientes. Resultados actuales: [results-F0.2.md](results-F0.2.md). El [informe histórico F0.0/F0.1](results-F0.0-F0.1.md) conserva su estado WARNING y sus bytes originales.

## Visualizar solamente el portal público

En Windows, abrir **`iniciar_sistema.bat`** con doble clic. Instala las
dependencias locales si falta Astro, construye la versión DEMO y abre el
navegador cuando inicia el servidor en `http://127.0.0.1:4321/`. Mantener la
ventana abierta y detener con **Ctrl+C**. Requiere Node 24 y npm 11.
Para acceder desde el celular, conectarlo a la misma red Wi-Fi y abrir la URL
**Network** que muestra Astro (por ejemplo, `http://192.168.1.105:4321/`; la IP
depende de la computadora y de la red). El lanzador usa `preview:lan`, que escucha
en `0.0.0.0`. Si Windows solicita permiso para Node.js, permitir redes privadas.
Si no conecta, revisar que la red sea privada y que el firewall permita TCP 4321
en ese perfil; el lanzador no modifica el firewall. Las redes de invitados pueden
impedir la comunicación entre dispositivos. Este acceso sirve el portal estático;
Django, PostgreSQL y el catálogo operativo conservan su configuración.
También se puede ejecutar `.\iniciar_sistema.bat` desde PowerShell;
usar `--no-open` para iniciar sin abrir el navegador o `--help` para ver la ayuda.

Desde la raíz del repositorio, con Node 24 y npm 11:

```powershell
npm.cmd --prefix frontend/public-site ci
npm.cmd --prefix frontend/public-site run build
npm.cmd --prefix frontend/public-site run preview -- --port 4321
```

Abrir <http://127.0.0.1:4321/>. No requiere Django, PostgreSQL ni `.env`. Detener con Ctrl+C. Rutas: `/`, `/acceso/`, `/aviso-de-privacidad/` y 404 personalizada. Ambos accesos conducen a una página de preparación sin formularios.

El comando manual `preview` conserva `--host 127.0.0.1`; `preview:lan` fija
`--host 0.0.0.0`. No repetir la opción `--host`. Validación histórica:
[informe local F0.2](reports/F0.2/local-launcher-validation.md). Acceso desde la red:
[validación LAN F1.1](reports/F1.1/lan-launcher-validation.md).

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

## Preparar el código para GitHub

`subir_repo.bat`, en la raíz, adapta el lanzador proporcionado para
`https://github.com/lfpadron/AstroNexus-CMC.git`. Requiere Git y Windows PowerShell;
sin argumentos muestra un menú. Desde PowerShell:

```powershell
.\subir_repo.bat help
.\subir_repo.bat check
.\subir_repo.bat diff-only
```

`check` y `diff-only` preparan los cambios en el índice local, sin red, commit ni
push. El segundo guarda un parche en la carpeta temporal del sistema, con fecha
UTC. Revisar ese parche antes de compartirlo: puede contener todo el código
preparado. Se conserva `.env.example`; se bloquean archivos de entorno privados,
respaldos, dependencias, cachés y artefactos locales, incluso si están rastreados.
Los `.jsonl` siguen bloqueados salvo tres evidencias históricas de métricas F3
(`document-performance-rounds.jsonl`): el lanzador comprueba su ruta exacta y su
hash de contenido Git, tanto en el índice como en cada commit pendiente. Una
modificación o un archivo nuevo requiere revisión; no se permite cualquier JSONL
por estar en `reports/`. Este ajuste conserva las evidencias y evita reescribir
el historial para resolver el bloqueo por extensión.
Los controles de nombres, tamaño y claves privadas no detectan todos los secretos
ni certifican que el contenido sea apto para publicación.

Guarda las llaves SSH fuera del proyecto. Git, el lanzador y el contexto de
construcción excluyen `key_astronexus_cmc` y `key_astronexus_cmc.pub`. Si ambas
llaves aparecen como archivos nuevos ya preparados, usa
`git restore --staged -- key_astronexus_cmc key_astronexus_cmc.pub` para conservarlas
en disco y retirarlas del índice. Después ejecuta `.\subir_repo.bat check`.
Si alguna llave privada ya se publicó, revócala y reemplázala.

Solo con autorización explícita para subir el código, ejecutar
`.\subir_repo.bat push` o `.\subir_repo.bat diff` (guarda también el parche).
Estos modos configuran `origin` si falta, rechazan otro destino, consultan el
remoto, solicitan el mensaje de commit cuando hay cambios y suben la rama actual.
No fuerzan ni fusionan historia, no envían etiquetas y no despliegan el portal.
Conservan los requisitos de publicación institucional de F0.2. La adaptación del
archivo no configura un remoto ni autoriza su ejecución en modo de subida.
Validación y límites: [informe del lanzador](reports/F0.2/git-upload-validation.md).
Corrección del bloqueo de métricas F3 y regresión local:
[informe de validación F3](reports/F3/runs/20261209T192005Z-git-upload-f0a8ab9f/git-upload-validation.md).

## Mapa

- `backend/`: Django, identidad permanente y auditoría mínima.
- `frontend/public-site/`: Astro estático y pruebas Playwright/axe.
- `institution.json`: configuración institucional compartida; sin secretos.
- `infrastructure/`: contenedores y bootstrap PostgreSQL.
- `scripts/`, `tests/`: operación local y validaciones.
- `docs/`, `reports/`: línea base, decisiones y evidencia.

F0.0/F0.1 aceptadas con reservas; etiqueta local `baseline-f0.1`. DEC-007 a DEC-011 ratificadas documentalmente. No iniciar F1.1 ni publicar sin revisión y autorización explícita. No existe etiqueta de aprobación de F0.2 ni remoto Git.

## Catálogo inmobiliario F1.1

Catálogo local PostgreSQL, administración CLI, importación/exportación Excel y demostración sintética. F1.2 agrega identidad y administración web; consultar la sección siguiente. Consultar [operación](docs/26-local-catalog-operations.md), [Excel](docs/27-office-excel-interchange.md) y [resultado](results-F1.1.md).

```powershell
uv run python backend/manage.py run_catalog_demo
```

Demostración: http://127.0.0.1:8000/demo/real-estate/ . La API de negocio permanece denegada y la demostración no consulta datos operativos. Los lanzadores locales anteriores se conservan.


## Portal privado F1.2

Identidad, invitaciones, MFA, permisos, sesiones y administración temporal implementados para revisión local. [Operación y reproducción](docs/37-local-identity-operations.md), [arquitectura](docs/32-identity-architecture.md), [catálogo web y Excel](docs/36-private-portal-and-excel.md) e [informe](results-F1.2.md). No hay registro público ni usuarios reales nuevos. El portal local está en `http://127.0.0.1:8000/portal/login/`; la demostración aislada usa el puerto 8001. La configuración de clave separada es obligatoria. No se publica ni inicia F1.3.

Las evidencias nuevas van a `reports/F1.2/runs/` y `outputs/F1.2/runs/` con identificadores únicos. Para las pruebas del sitio público use `uv run python scripts/compose.py stop`, conservando los volúmenes. Los resultados y ubicaciones anteriores se conservan como historia.

## Implementación documental F3 — actualización autorizada

Gestión documental F3A–F3G disponible para revisión local sintética. Consulte [operación y comandos](docs/68-local-document-operations.md), [arquitectura](docs/56-document-architecture.md), [validación y límites](docs/70-document-validation-and-limitations.md) e [informe de entrega](results-F3.md). La demostración usa una copia PostgreSQL nueva y el puerto 8001. Los archivos reales permanecen bloqueados mientras el motor antimalware y sus firmas no estén validados. F4, publicación y baseline-f3 requieren autorización posterior.
