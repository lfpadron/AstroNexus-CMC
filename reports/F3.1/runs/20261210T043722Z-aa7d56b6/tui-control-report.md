# TUI de control de Preview 0.1

Fecha local: 9 de diciembre de 2026, America/Mexico_City. Complemento F3.1; no reemplaza el cierre histórico ni constituye aceptación humana.

Resultado funcional: **PASS**. Clasificación de entrega: **WARNING**, por LAN bloqueada, revisión humana pendiente y cuatro avisos moderados en la auditoría npm.

## Entrega

- `control_tui.bat`: abre el proyecto desde cualquier directorio, sincroniza `uv.lock` y lanza la TUI con Python 3.14 y UTF-8.
- `scripts/control_tui.py`: ocho botones, estados confirmados y consulta repetida antes de actuar. Incluye campo local copiable, campo LAN bloqueado, exportación privada a Excel y ejecución literal de `backup-astronexus.bat`.
- `tests/test_control_tui.py`: 48 casos, criterios TUI-001–020. Textual 8.2.8 queda fijado como dependencia de desarrollo.
- Documentación actualizada: README, guía 71, ADR-028, trazabilidad 11 y riesgos 14. Solo se leyeron los dos archivos de Astro-chambas indicados como ejemplos; no se modificó ese proyecto.

El respaldo se habilita con **la demo apagada y Podman disponible**. «Apagar» conserva la máquina compartida; «Cerrar» conserva el estado de la demo. Una consulta fallida, otro propietario, un bloqueo o recursos insuficientes no habilitan mutaciones. No se recrean fixtures, contraseñas o vigencias al iniciar.

## Validación ejecutada

Cada intento conserva ID, comando, estado y evidencia en [tui-validations-verified.json](tui-validations-verified.json). Los resultados previos e intermedios permanecen separados.

| Criterio | Estado | Comando / evidencia |
|---|---|---|
| TUI-001–020: estados, fallos, pertenencia, recursos, teclado y despacho | PASS | `uv run pytest tests/test_control_tui.py --no-cov -q`; [48 casos](../20261210T042946Z-8e859674/pytest.xml) |
| TUI + operaciones Preview + credenciales | PASS | `uv run pytest tests/test_control_tui.py tests/test_preview_operations.py tests/test_preview_credentials.py --no-cov -q`; [134 casos](../20261210T044251Z-78dd2ae4/pytest.xml) |
| Regresión acumulativa PostgreSQL | PASS acumulativo | 813 casos únicos; [ejecución inicial](../20261210T042408Z-c5a8d10a/pytest.xml), [129 casos repetidos con prefijo correcto](../20261210T044657Z-41daa7e9/pytest.xml), más la prueba final de recursos de la TUI |
| Cobertura Python propia | PASS | **90.0240%**, umbral 90 sin cambios; [medición](coverage-verified.json), [comando de umbral](TUI-COVERAGE-GATE.log) |
| Cobertura del módulo TUI final | PASS | **91.4667%**; [medición parcial conservada](../20261210T043256Z-8704a888/coverage.json) |
| `uv sync --locked`, Ruff, formato y mypy | PASS | [Controles iniciales](../20261210T042353Z-018ce226/checks.json) y [controles sobre el código final](../20261210T042723Z-cd59ecf5/checks.json) |
| Django, drift y migraciones Preview | PASS | `check`, `makemigrations --check --dry-run`, `migrate --check` con la base de la referencia activa; [evidencia](../20261210T042723Z-cd59ecf5/TUI-QA-014-current-migrations.log) |
| Compose y build Astro | PASS | Proveedor local documentado; [Compose](../20261210T042353Z-018ce226/TUI-QA-008-compose.log), [Astro en destino nuevo](../20261210T042723Z-cd59ecf5/TUI-QA-018-astro.log) |
| Construcción, encendido, apagado y respaldo desde el controlador | PASS | `scripts.control_tui.perform(...)`; [ejecución real](../20261210T043355Z-0204558b/checks.json), [construcción previa](../20261210T043116Z-0fe63b05/checks.json) |
| Ingreso único, enlaces, login/logout y axe | PASS | `npm run test:e2e -- --config=playwright.preview.config.ts --grep F31-E2E-001`; [Playwright](../20261210T043355Z-0204558b/TUI-QA-012-playwright-axe.log) |
| CSV privado y solicitud de apertura en Excel | PASS | Ejecución real del botón; [evidencia sin credenciales](../20261210T043056Z-d54a63bc/excel.json). Inspección visual del contenido de Excel: NOT RUN |
| Persistencia, respaldo y restauración aislada instrumentados | PASS | [Ciclo real](../20261210T050031Z-7a7e123a/instrumented-cycle.json): construcción, dos arranques, apagado, respaldo y restauración a un destino nuevo e inactivo; tablas del origen y referencia activa sin cambios |
| Arranque de máquina Podman detenida | NOT RUN real | La máquina compartida ya estaba encendida y no se detuvo. Comando y guardianes cubiertos por TUI-004/010 |
| Apertura del navegador predeterminado por botón | NOT RUN real | Despacho y fallos probados en TUI-012; navegación HTTP real verificada separadamente con Playwright |
| LAN y teléfono físico | BLOCKED | `uv run python -m scripts.preview lan-enable`; [guardián ejecutado](../20261210T043644Z-e8c7cd91/preview-operation.json). Faltan HTTPS confiable y restricciones verificadas |
| Auditoría Python | PASS | `uv run pip-audit --format json`; [resultado](../20261210T042353Z-018ce226/TUI-QA-009-python-audit.log) |
| Auditoría npm | FAIL | Cuatro dependencias con avisos moderados en Astro/svgo/css-select/css-what; [resultado](../20261210T042353Z-018ce226/TUI-QA-010-npm-audit.log). No se alteró el lockfile JS ni se aplicó la propuesta automática de cambio mayor |
| Revisión humana de terminal / lector de pantalla | NOT RUN | El piloto y las capturas no acreditan aceptación humana ni WCAG completa |
| Estado final y diff | PASS | [Cierre](final-checks.json): demo STOPPED, máquina running, imágenes vigentes; `git diff --check` |

## Intentos conservados y metodología

La primera prueba de interfaz dentro del sandbox quedó bloqueada antes de abrir Textual: Windows rechazó el socket local de `asyncio`. Se detuvieron únicamente esos procesos de prueba propios y se repitió con acceso local. El intento de selección de dirección con Ctrl+A detectó el atajo distinto de Textual; se añadió el atajo solicitado y copia nativa de Windows. Los [dos fallos de interfaz](../20261210T041941Z-8133018a/pytest.xml) se conservan.

La construcción y una prueba histórica de despacho fallaron por menos de 1 GiB de RAM disponible. El responsable liberó memoria; se mantuvieron los guardianes y se repitieron las comprobaciones. La TUI también muestra y aplica esa limitación. No se cerraron aplicaciones ajenas ni se detuvo Podman.

La ejecución global inicial tuvo **683 aprobaciones y 129 fallos**: el ejecutor de validación eligió `test_tui_...`, mientras que los archivos sintéticos exigen `test_f3_...`. El rechazo antimalware fue correcto. Los 129 casos se repitieron y aprobaron en una base nueva con el prefijo documentado. No se modificó ningún guardián ni se sustituyó PostgreSQL. Esto es validación acumulativa, no una afirmación de que la primera ejecución global haya pasado.

Las mediciones de subconjuntos conservaron su salida FAIL de cobertura global, porque no ejecutan todo el proyecto. Para la medición final se combinó la regresión con la repetición corregida y el ciclo real instrumentado. Se retiró **solo de la copia combinada** la medición anterior de `control_tui.py`, realizada antes del ajuste de recursos, y se incorporó su medición final. Los archivos originales, exclusiones y umbral permanecen intactos. Las fuentes y hashes están en `tui-validations-verified.json`.

El primer ciclo instrumentado falló al consultar PostgreSQL después de que el apagado ordinario lo detuviera al no haber clientes. Se conservó el [fallo del ejecutor de validación](../20261210T045751Z-47516bc6/checks.json). El ejecutor reinició únicamente PostgreSQL del proyecto para comprobar los hashes y el ciclo siguiente pasó. No hubo corrección ni cambio del código operativo por este evento.

El primer `migrate --check` apuntó a la base histórica de desarrollo y detectó sus migraciones pendientes. Esa base no se migró; el chequeo sobre la instancia Preview activa pasó. La restauración nueva comprueba datos, esquema, archivos y clave; autenticación del destino restaurado: NOT RUN. No se activa ese destino ni se declara custodia independiente.

## Uso y límites

Ejecutar `control_tui.bat`. F5 actualiza; Ctrl+Q cierra cuando no hay operación en curso. La dirección local se copia con Ctrl+A/Ctrl+C. El campo LAN queda vacío y deshabilitado; `127.0.0.1` no se presenta como dirección para un teléfono.

La [captura final](../../../../outputs/F3.1/runs/20261210T043722Z-aa7d56b6/tui-live.png) muestra los controles habilitados con la demo detenida. Se conservan los volúmenes, las bases de prueba, los respaldos, las claves y los reportes anteriores. No se publicó, desplegó, creó baseline-f3.1 ni inició F4. Las reservas históricas de F3/F3.1 permanecen vigentes.
