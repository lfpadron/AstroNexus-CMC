# Corrección del bloqueo de subir_repo.bat

Fecha: 9 de diciembre de 2026, America/Mexico_City. Alcance: corregir el bloqueo
local reportado, sin publicar ni desplegar. Resultado de la regresión ejecutada:
**PASS**, con los límites que se detallan abajo. No constituye aceptación F3.

## Causa y cambio

La regla general `**/*.jsonl` bloqueaba tres evidencias ya incorporadas al commit
`9da3cfc4c8770a98c216343645da256f038fef83`, antes de preparar cambios o crear un
parche. Las genera `tests/document_capacity.py`: cada archivo contiene 30 filas
de métricas de operaciones sintéticas, con etiquetas y valores numéricos. Se
verificó su estructura sin imprimir el contenido ni datos de documentos.

`subir_repo.bat` conserva el bloqueo general de JSONL y agrega tres excepciones
por ruta exacta **y blob Git**. Se verifican en el índice y en cada commit
pendiente, incluido un commit antiguo cuyo archivo fue restaurado después:

| Ejecución bajo `reports/F3/runs/` | Archivo | Blob permitido |
|---|---|---|
| `20261208T044910Z-bccd72de` | `document-performance-rounds.jsonl` | `99add0d10c4998b842f57f67881bcdd47b9d93c1` |
| `20261208T051532Z-b7eb5fdc` | `document-performance-rounds.jsonl` | `812cb50a1069f8133b5749a577f04eb711fd9a6d` |
| `20261208T051808Z-5bf9e141` | `document-performance-rounds.jsonl` | `9d449cca0a9f0897858f55c1322719d7282f6f99` |

La excepción no permite cualquier archivo bajo `reports/`, ni versiones nuevas
de estos archivos. Las comprobaciones de claves privadas y tamaño siguen
aplicándose. No se borraron evidencias ni se reescribió historia. README explica
el alcance y `tests/git_upload_validation.ps1` conserva una regresión ejecutable.
No cambia la arquitectura ni requiere una decisión ADR nueva; siguen vigentes
las reservas y restricciones de `docs/16-delivery-roadmap.md` y `results-F3.md`.

## Validación ejecutada

Comando reproducible desde la raíz:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tests/git_upload_validation.ps1
```

Cada ejecución crea un informe único en `reports/F3/runs/` y fixtures sintéticos
aislados en `.cache/git-upload/`. La comprobación real usa índice y objetos Git
alternos; las pruebas que crean commits lo hacen solamente en los fixtures.
No requieren PostgreSQL ni acceden a la red. El parche de prueba contiene datos
sintéticos y se guarda en una ruta temporal única conforme al lanzador.

Estados y comandos individuales: [registro JSON](git-upload-validation.json).

| ID | Estado | Comprobación ejecutada |
|---|---|---|
| BAT-F3-001 | PASS | Parser PowerShell y modo `help` |
| BAT-F3-002 | PASS | Estructura y tipos de las tres evidencias originales |
| BAT-F3-003 | PASS | `check` sobre el proyecto real con índice y objetos aislados; excepciones presentes y archivos privados excluidos |
| BAT-F3-004 | PASS | Preparación de las tres evidencias exactas en fixture con espacios en la ruta |
| BAT-F3-005 | PASS | Aceptación de las evidencias exactas en la historia pendiente |
| BAT-F3-006 | PASS | `diff-only` genera un parche local sintético |
| BAT-F3-007 | PASS | Rechazo de evidencia permitida cuyo contenido se modificó en el índice |
| BAT-F3-008 | PASS | Rechazo de modificación histórica aunque el commit más reciente restaure el original |
| BAT-F3-009 | PASS | JSONL nuevo fuera de las excepciones excluido de preparación automática |
| BAT-F3-010 | PASS | JSONL no permitido previamente preparado rechazado |
| BAT-F3-011 | PASS | JSONL agregado y después eliminado sigue bloqueando la historia |
| BAT-F3-012 | PASS | `.env` sintético preparado por separado rechazado |
| BAT-F3-013 | PASS | `.env` agregado y eliminado sigue bloqueando la historia |
| BAT-F3-014 | PASS | Marcador inválido de clave privada sintética rechazado |
| BAT-F3-015 | PASS | HEAD, SHA-256 del índice original y SHA-256 de las evidencias originales intactos |
| BAT-F3-016 | NOT RUN | Fetch, commit y push reales: no se solicitaron en esta corrección |
| BAT-F3-017 | NOT RUN | uv sync, pytest, Ruff, mypy, Django/migraciones, Astro, Compose, Playwright/axe y auditorías: cambio limitado al lanzador, prueba PowerShell y documentación |
| BAT-F3-018 | PASS | `git -c core.whitespace=cr-at-eol diff --check`: respeta los finales CRLF existentes del BAT y comprueba espacios sobrantes |

Diagnóstico preservado: el `git diff --check` inicial reportó **FAIL** por los
caracteres CR de los finales CRLF del BAT. No se transformó todo el archivo ni se
cambiaron configuraciones Git persistentes. BAT-F3-018 reconoce ese formato de
línea mediante la opción específica de Git; los controles de espacios siguen
activos. La sintaxis y ejecución del BAT se validaron con Windows PowerShell.

## Límites y preservación

Quince criterios del runner pasaron; los dos criterios omitidos conservan estado
NOT RUN. La comprobación de espacios se ejecutó por separado. No se atribuyen
estos resultados a la batería de la aplicación ni se renuevan sus evidencias
históricas. No se verificaron autenticación, disponibilidad ni reglas de GitHub.

Los cambios previos en `docs/68-local-document-operations.md`, el lanzador y
script de usuarios demo, y sus dos directorios de informes se conservaron.
El índice original y HEAD no cambiaron. No se iniciaron servicios, fases,
aceptaciones, etiquetas baseline ni tareas programadas.

Las excepciones documentan exclusivamente estos tres archivos revisados. Una
nueva evidencia JSONL requiere revisión de contenido antes de ampliar la lista.
Los controles del lanzador no son un escáner completo de secretos y no autorizan
publicar. Un parche debe revisarse antes de compartirlo.
