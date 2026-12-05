# AstroNexus CMC — Resultados F1.1A+B+C+D

Producto de Astrogato Labs. Fecha de referencia: 2026-12-04, America/Mexico_City. Evidencia técnica con timestamps UTC. Este sistema no es un expediente clínico.

## 1. Resumen ejecutivo

Estado general **WARNING**: F1.1A+B+C+D utilizable y preparada para revisión en el contexto local autorizado. Modelo PostgreSQL, Excel, auditoría, contrato/API protegida y demo sintética implementados. 140 pruebas únicas aprobadas: 83 anteriores y 57 nuevas; cero fallas finales. No se declara operación real ni integración externa.

## 2. Estado inicial del proyecto

F0.2 aceptada con reservas. HEAD inicial f780d8a12bd4edb410c96d84eb952b57d478dcf9. Se detectaron README, dos lanzadores y cuatro evidencias locales posteriores: se conservaron en commit 3a300df antes del desarrollo. No se ejecutó subir_repo.bat ni se inspeccionaron otros proyectos. Inventario inicial en reports/F1.1/initial-inspection.json.

## 3. Establecimiento de baseline-f0.2

Etiqueta anotada creada sobre el cierre completo aceptado; objeto tag c0ae5d7d2d519e4df699162d18068d320a04a93b. El candidato F0.2 fue 0bceb5cff56ab7a8f52cc58ad7c2b4d073f6a0c0; su cierre solo cambió tres archivos documentales. La etiqueta no incorpora retroactivamente lanzadores posteriores.

## 4. Hash del commit etiquetado

`f780d8a12bd4edb410c96d84eb952b57d478dcf9`. Ver baseline-manifest.json para justificación, hash del tag e inventario protegido.

## 5. Aceptación y accesibilidad F0.2

Las seis MAN-A11Y-001…006 quedan PASS reportado por el propietario en f02-acceptance-and-accessibility.json. No se inventan fecha de ejecución, navegador, lector, dispositivo ni mediciones. Los informes originales no cambian; estos PASS no se transfieren a la nueva interfaz.

## 6. Ratificación DEC-012 a DEC-016

Commit ca80796: unicidad por edificio incluso inactivos; importación revisada y atómica; ausencias sin cambios; renombrado/movimiento explícitos con UUID; administración por CLI hasta F1.2. Documento 17 y AGENTS actualizados antes de programar.

## 7. Integridad histórica

PASS: 86 archivos históricos comparados por SHA-256 e intactos. Los dos lanzadores existentes se conservan. Los cinco dumps anteriores conservan SHA-256 y las cinco restauraciones anteriores permanecen. Los cinco eventos de auditoría existentes antes de migrar conservan digest exacto. Evidencias en integrity-check.json y retention-inventory.json.

## 8. Modelo inmobiliario

Institution → Campus → Building → Floor → Office. UUID permanente, códigos normalizados, nombres, orden explícito, descripción opcional y timestamps UTC. Instancia CMC: 1 institución, 1 sede, 1 edificio, 12 pisos y 0 consultorios oficiales. Documento 25 y ADR-006.

## 9. Restricciones PostgreSQL

Unicidad por ámbito mediante índices funcionales; FK y FK compuesta de piso/edificio; padres y UUID inmutables; controles de texto; PROTECT y rol operativo sin DELETE/TRUNCATE/DDL. Las garantías ordinarias no cubren un propietario/superusuario que altere controles.

## 10. Migraciones

Nuevas real_estate 0001/0002 y audit 0004/0005. Ejecutadas desde base vacía de pytest y fuente sintética, y sobre baseline local después del respaldo previo verificado. Sin drift ni migraciones pendientes. No se editaron migraciones antiguas.

## 11. Estados y disponibilidad efectiva

Cada entidad conserva su estado individual. La disponibilidad efectiva exige todos los ancestros activos. Inactivar o reactivar no reescribe descendientes. Serialización de consultorios en una consulta y jerarquía en cinco, sin N+1 observado.

## 12. Bootstrap institucional

CMC / Revolución 1225 / CMC; códigos CMC / REV1225 / CMC; PB y 1…11. Requiere dry-run o confirmación y no corre al arrancar. Segunda ejecución sin altas y UUID estables; discrepancias de nombre/estado se reportan sin sobrescribir. Sin consultorios inventados en el catálogo oficial.

## 13. Servicios de negocio

Altas, actualizaciones permitidas, activación/inactivación, renombrado y movimiento dentro del mismo edificio; consultas, resumen y validación. Transacciones y locks ordenados por jerarquía. Altas bajo ancestros inactivos rechazadas. Pruebas de rollback temprano y después de todas las filas/auditorías insertadas.

## 14. Comandos disponibles

bootstrap_cmc_catalog, list_real_estate, create_real_estate, update_real_estate, set_real_estate_status, rename_office, move_office, office_template, import_offices, export_offices y run_catalog_demo. Opciones exactas en documento 26 y `manage.py <comando> --help`.

## 15. Auditoría

Eventos de creación por entidad, actualización, estado, renombrado, movimiento y resumen de importación. Correlación, timestamp del servidor y metadatos acotados. Actor nulo y canal local_admin distinguen operación local de autenticación humana; no se afirma identidad verificada. Auditoría y negocio comparten transacción.

## 16. Integridad institucional de nuevos eventos

Trigger verifica institución existente, entidad perteneciente y tipo/canal/actor compatibles para eventos inmobiliarios nuevos. Prueba SQL adicional rechaza institución existente equivocada, actor ficticio, canal, tipo y claves incompatibles. Eventos históricos opcionales/sintéticos conservados. No hay FK global retroactiva.

## 17. Plantilla Excel

`outputs/F1.1/plantilla-consultorios-v1.xlsx`: Instrucciones, Consultorios vacío, Pisos permitidos. Tipos texto, encabezados versionados, panes y estilos legibles. Se inspeccionaron renders de todas las hojas y el contenido completo del archivo guardado. Los cuatro entregables pasan los verificadores de estilo y fórmulas; el ajuste final de formato e impresión conserva valores y tipos, con lectura del importador nuevamente comprobada. excel-deliverables.json registra hashes antes y después: los planes de ejemplo documentan su ejecución previa y no deben reutilizarse para aplicar un archivo modificado.

## 18. Archivo sintético de ejemplo

`outputs/F1.1/ejemplo-sintetico-consultorios-v1.xlsx`: 250 filas deterministas distribuidas en 12 pisos, estados y acentos. Separado de la plantilla. Las exportaciones sintéticas de consulta e importable también están en outputs/F1.1. Los UUID de ejecución de pruebas no son identificadores de sistemas externos.

## 19. Validación de importación

Encabezados, tipos sin conversiones ambiguas, obligatorios, límites, pisos del edificio, duplicados normalizados, movimientos implícitos, estados y descripciones. Un cero numérico en descripción se rechaza. Las ausencias se conservan. Documento 27 y pruebas XLS.

## 20. Dry-run

No escribe negocio ni auditoría. JSON y Markdown con fecha UTC, versión, edificio, SHA-256, filas clasificadas, conteos, advertencias, cambios autorizados y huella. Los diffs de descripción usan hashes. Ejemplo ejecutado: import-dry-run-example.json/.md, exclusivamente sintético.

## 21. Aplicación transaccional

Exige archivo, edificio, plan y --confirm. Relee los bytes, comprueba la integridad del comprobante y reconstruye el plan con estado actual bajo bloqueo. Plan obsoleto o alterado se rechaza. Importación sintética de 250: PASS. Repetición revisada sin cambios conserva negocio/UUID y no duplica eventos de cambio; registra resumen de operación.

## 22. Exportación

Consulta con UUID, identificador, descripción, piso/código/nombre, edificio y estados. Filtros jerárquicos y de estado. Modo compatible exige edificio y devuelve el formato importable. La exportación de consulta no se acepta como entrada. Texto literal seguro frente a prefijos de fórmula.

## 23. Seguridad de archivos

5 MiB de archivo, 25 MiB descomprimidos, 100 entradas ZIP, 3 hojas, 5000 filas; lectura acotada incluso si cambia el archivo. Rechazo de macros, fórmulas, enlaces/objetos externos, XML con entidades, formatos alternativos, ocultos, combinaciones y corrupción. openpyxl 3.1.5/defusedxml probados con Python 3.14.3. No certifica seguridad absoluta de todo archivo futuro.

## 24. Concurrencia

PASS: sesiones reales independientes, duplicado normalizado, renombrado ocupado, importaciones simultáneas, inactivación contra alta y movimiento contra plan. Un competidor se rechaza cuando corresponde; se comprueba estado persistido y auditoría. Los bloqueos son por jerarquía/edificio, no un bloqueo global del catálogo.

## 25. API REST

Cinco familias versionadas y detalle por UUID, serializadores, filtros, orden y paginación 25/máximo 100 preparados. Consultas y paginación probadas directamente. No hay writes registrados. Documento 28 y contrato JSON Schema.

## 26. Estado de autorización

DenyAll explícito para usuarios anónimos y autenticados, con DEBUG true/false. Ninguna bandera, token o cuenta provisional habilita negocio. La API está preparada técnicamente, pero su uso operativo permanece bloqueado hasta identidad/autorización aprobadas.

## 27. Contrato de integración

Schema Draft 2020-12 validado con formatos y ejemplo sintético. Identidad UUID, códigos visibles, estados, orden, UTC y estrategia futura de correspondencia separados. No se modificó control de acceso externo ni se creó sincronización. DEC-010 sigue condicionada.

## 28. Interfaz de demostración

Django Templates, proveedor sintético separado, 250 espacios, búsqueda/filtros, resumen y estados textuales. Arranque local mediante run_catalog_demo sin preflight de migraciones; no cambia settings, API ni permisos del backend. Prueba con PostgreSQL detenido: PASS. Sin enlace desde Astro hacia catálogo interno.

## 29. Capturas

reports/F1.1/screenshots/catalog-{desktop,tablet,mobile,filtered,inactive-floor,empty-results,zoom-200}.png. Capturas de estados incluyen resultados. Texto 200% comprobado a ancho 320; captura ilustrativa adicional a 768. Los renders Excel están en excel-previews/.

## 30. Accesibilidad

6 Playwright nuevos y axe en escritorio/tableta/móvil: PASS, cero infracciones reportadas. Teclado, foco, salto, reflujo, texto 200% y movimiento reducido comprobados automáticamente. Checklist humano F1.1: seis NOT RUN; no se afirma conformidad integral WCAG 2.2 AA.

## 31. Pruebas anteriores

83/83: 49 Python, 13 Node y 21 Playwright. No se redujeron criterios; los únicos cambios en pruebas históricas de navegador redirigen evidencia hacia F1.1 para preservar F0.2. Cada prueba histórica se cuenta una sola vez.

## 32. Pruebas nuevas

57 únicas: 51 Python y 6 Playwright. Total 140: Python 100, Node 13, navegador 27. Python se ejecutó en una suite de 99 y una prueba adicional nueva de alcance institucional; JUnit separados y cobertura combinada sobre el mismo código. No se suman las repeticiones de depuración.

## 33. Fallas y pendientes

Cero fallas finales. Fallas intermedias corregidas: comparación textual de casts restaurados, instalación npm bloqueada, lanzador de demo y reflujo 200%. Se conservan reportes de restauración de intentos anteriores. Pendientes: seis comprobaciones humanas, Docker con daemon, host Ubuntu, memoria de proceso y escaneo específico de imágenes base.

## 34. Cobertura

98.55%: 1153 de 1170 sentencias. Umbral >=90% conservado. Se incluyen apps, configuración y scripts propios. Exclusiones preexistentes de migraciones/declaración de apps/settings base documentadas; migraciones se prueban directamente en PostgreSQL. .cache, .venv, node_modules y artefactos no se tratan como código propio.

## 35. Rendimiento

- template_seconds: 0.0965 s.
- dry_run_seconds: 0.0685 s.
- apply_seconds: 10.9809 s.
- export_seconds: 0.3570 s.
- hierarchy_seconds: 0.0175 s.
- search_filter_seconds: 0.0070 s.

Jerarquía: 5 consultas; búsqueda/filtro: 1. Una ejecución sintética local; no constituye SLO ni prueba de escala productiva. Memoria de proceso: NOT RUN.

## 36. Auditoría de dependencias

uv sync --locked, Ruff, formato, mypy y checks Django/migraciones PASS. pip-audit y npm audit: cero vulnerabilidades conocidas reportadas en esta ejecución. Se añadieron dependencias de Excel y validación de contrato, con lock. package-lock.json no cambió. No se escanearon específicamente las imágenes base.

## 37. Podman y Docker

Podman: build Linux, arranque, HTTP/health, API denegada, UID no privilegiado, raíz de solo lectura para aplicaciones y persistencia PASS. Docker Compose sintaxis PASS; daemon Docker BLOCKED. No se instaló otro motor ni se creó máquina virtual adicional.

## 38. Windows y Ubuntu

Windows: uv, Django/PostgreSQL, npm/Astro, Playwright y herramientas locales ejecutados. Linux: imágenes bajo Podman. Host Ubuntu independiente: NOT RUN; no se equipara contenedor Linux con validación de ese host.

## 39. Respaldos y restauraciones

12 dumps y 12 bases restore_check conservados, incluidos los cinco anteriores intactos; una fuente sintética adicional retenida. Respaldo previo a migración y restauración final PASS. Restauración de 250 consultorios compara datos/UUID/estados, restricciones, triggers, funciones y grants; pruebas directas de auditoría/unicidad. No hubo restauración sobre origen ni limpieza.

## 40. Matriz de criterios

| ID | Estado | Criterio |
|---|---|---|
| CAT-001 | PASS | Modelo Institution operativo. |
| CAT-002 | PASS | Modelo Campus operativo. |
| CAT-003 | PASS | Modelo Building operativo. |
| CAT-004 | PASS | Modelo Floor operativo. |
| CAT-005 | PASS | Modelo Office operativo. |
| CAT-006 | PASS | UUID permanentes. |
| CAT-007 | PASS | Unicidad por ámbito protegida en PostgreSQL. |
| CAT-008 | PASS | Unicidad de consultorio por torre. |
| CAT-009 | PASS | Consistencia torre-piso-consultorio protegida. |
| CAT-010 | PASS | Rechazo de relaciones huérfanas. |
| CAT-011 | PASS | Descripción opcional. |
| CAT-012 | PASS | Ordenamiento explícito de pisos. |
| CAT-013 | PASS | Códigos de piso no limitados a enteros. |
| CAT-014 | PASS | Estado individual. |
| CAT-015 | PASS | Disponibilidad efectiva. |
| CAT-016 | PASS | Inactivación sin modificar estados descendientes. |
| CAT-017 | PASS | Reactivación sin activar descendientes previamente inactivos. |
| CAT-018 | PASS | Conservación de UUID al renombrar. |
| CAT-019 | PASS | Conservación de UUID al mover entre pisos. |
| CAT-020 | PASS | Rechazo de movimientos entre torres. |
| CAT-021 | PASS | Protección frente a eliminación accidental. |
| CAT-022 | PASS | Bootstrap idempotente. |
| CAT-023 | PASS | Doce pisos iniciales correctos. |
| CAT-024 | PASS | Ausencia de consultorios oficiales inventados. |
| CAT-025 | PASS | Consultas eficientes de jerarquía. |
| CAT-026 | PASS | Operaciones concurrentes consistentes. |
| XLS-001 | PASS | Plantilla Excel generada. |
| XLS-002 | PASS | Instrucciones incluidas. |
| XLS-003 | PASS | Plantilla sin datos ficticios importables. |
| XLS-004 | PASS | Archivo de ejemplo sintético separado. |
| XLS-005 | PASS | Validación de encabezados. |
| XLS-006 | PASS | Validación de tipos. |
| XLS-007 | PASS | Validación de campos obligatorios. |
| XLS-008 | PASS | Validación de pisos existentes. |
| XLS-009 | PASS | Detección de duplicados internos. |
| XLS-010 | PASS | Detección de duplicados normalizados. |
| XLS-011 | PASS | Rechazo de fórmulas. |
| XLS-012 | PASS | Rechazo de formatos no autorizados. |
| XLS-013 | PASS | Límites de procesamiento. |
| XLS-014 | PASS | Rechazo de archivos corruptos. |
| XLS-015 | PASS | Dry-run sin cambios de negocio. |
| XLS-016 | PASS | Reporte de altas, cambios, sin cambios y errores. |
| XLS-017 | PASS | Hash del archivo. |
| XLS-018 | PASS | Confirmación explícita. |
| XLS-019 | PASS | Revalidación del plan. |
| XLS-020 | PASS | Rechazo de plan obsoleto. |
| XLS-021 | PASS | Importación atómica. |
| XLS-022 | PASS | Rollback completo ante error. |
| XLS-023 | PASS | Conservación de UUID. |
| XLS-024 | PASS | Conservación de registros ausentes. |
| XLS-025 | PASS | Rechazo de movimientos implícitos. |
| XLS-026 | PASS | Ausencia de renombrados inferidos. |
| XLS-027 | PASS | Reimportación idempotente en datos de negocio. |
| XLS-028 | PASS | Exportación Excel. |
| XLS-029 | PASS | Protección contra inyección de fórmulas. |
| XLS-030 | PASS | Escenario sintético de 250 consultorios. |
| RE-AUD-001 | PASS | Auditoría de creación. |
| RE-AUD-002 | PASS | Auditoría de actualización. |
| RE-AUD-003 | PASS | Auditoría de inactivación. |
| RE-AUD-004 | PASS | Auditoría de reactivación. |
| RE-AUD-005 | PASS | Auditoría de renombrado. |
| RE-AUD-006 | PASS | Auditoría de movimiento. |
| RE-AUD-007 | PASS | Auditoría de importación aplicada. |
| RE-AUD-008 | PASS | Correlación de operaciones. |
| RE-AUD-009 | PASS | Atomicidad entre negocio y auditoría. |
| RE-AUD-010 | PASS | Actor local diferenciado de usuario autenticado. |
| RE-AUD-011 | PASS | Metadatos limitados. |
| RE-AUD-012 | PASS | Eventos históricos preservados. |
| RE-AUD-013 | PASS | Protección PostgreSQL preservada. |
| RE-AUD-014 | PASS | Integridad institucional de nuevos eventos conforme a la estrategia documentada. |
| RE-API-001 | PASS | API versionada. |
| RE-API-002 | PASS | Serializadores de catálogo. |
| RE-API-003 | PASS | Consultas y filtros. |
| RE-API-004 | PASS | Paginación. |
| RE-API-005 | PASS | UUID expuestos según contrato. |
| RE-API-006 | PASS | Disponibilidad efectiva. |
| RE-API-007 | PASS | Acceso anónimo denegado. |
| RE-API-008 | PASS | Acceso sin permisos denegado. |
| RE-API-009 | PASS | Ausencia de autenticación provisional. |
| RE-API-010 | PASS | Ausencia de bypass por DEBUG. |
| INT-001 | PASS | Contrato inmobiliario versionado. |
| INT-002 | PASS | Esquema JSON validable. |
| INT-003 | PASS | Ejemplos sintéticos. |
| INT-004 | PASS | Estrategia de correspondencia documentada. |
| INT-005 | PASS | Ausencia de modificaciones a control de acceso. |
| INT-006 | PASS | Ausencia de sincronización externa. |
| RE-UI-001 | PASS | Interfaz de demostración. |
| RE-UI-002 | PASS | Datos exclusivamente sintéticos. |
| RE-UI-003 | PASS | Aislamiento del catálogo operativo. |
| RE-UI-004 | PASS | Resumen de entidades. |
| RE-UI-005 | PASS | Búsqueda por identificador. |
| RE-UI-006 | PASS | Búsqueda por descripción. |
| RE-UI-007 | PASS | Filtro por piso. |
| RE-UI-008 | PASS | Filtro por estado. |
| RE-UI-009 | PASS | Estado individual visible. |
| RE-UI-010 | PASS | Disponibilidad efectiva visible. |
| RE-UI-011 | PASS | Estados no dependientes del color. |
| RE-UI-012 | PASS | Resultados vacíos accesibles. |
| RE-UI-013 | PASS | Navegación mediante teclado. |
| RE-UI-014 | PASS | Diseño responsivo. |
| RE-UI-015 | PASS | Texto ampliado al 200%. |
| RE-UI-016 | PASS | Axe-core ejecutado. |
| RE-UI-017 | PASS | Ausencia de administración web operativa. |
| RE-UI-018 | PASS | Checklist humano específico. |
| RE-UI-019 | PASS | Capturas representativas. |
| OP-RE-001 | PASS | Línea base F0.2 establecida |
| OP-RE-002 | PASS | DEC-012 a DEC-016 ratificadas |
| OP-RE-003 | PASS | Integridad de informes y evidencias históricas |
| OP-RE-004 | PASS | Regresión de 83 pruebas anteriores |
| OP-RE-005 | PASS | Cobertura Python >=90% |
| OP-RE-006 | PASS | Ruff y formato |
| OP-RE-007 | PASS | mypy estricto |
| OP-RE-008 | PASS | Migraciones desde base vacía |
| OP-RE-009 | PASS | Migración desde baseline anterior |
| OP-RE-010 | PASS | Grants y rechazo de DDL/DELETE/TRUNCATE |
| OP-RE-011 | PASS | Integración PostgreSQL real |
| OP-RE-012 | PASS | Concurrencia ejecutada |
| OP-RE-013 | PASS | Restauración aislada del dominio, datos y controles |
| OP-RE-014 | PASS | Astro independiente de Django y PostgreSQL |
| OP-RE-015 | PASS | Build Astro y lockfiles |
| OP-RE-016 | PASS | Podman local y persistencia |
| OP-RE-017 | PASS | Sintaxis Docker Compose |
| OP-RE-018 | PASS | Ausencia de operaciones destructivas |
| OP-RE-019 | PASS | Ausencia de publicación remota |
| OP-RE-020 | PASS | Datos exclusivamente sintéticos y secretos excluidos |
| OP-RE-021 | BLOCKED | Docker con daemon independiente |
| OP-RE-022 | NOT RUN | Host Ubuntu independiente |
| RE-MAN-A11Y-001 | NOT RUN | Teclado humano |
| RE-MAN-A11Y-002 | NOT RUN | Lector NVDA |
| RE-MAN-A11Y-003 | NOT RUN | Zoom humano 200% |
| RE-MAN-A11Y-004 | NOT RUN | Contraste/percepción humana |
| RE-MAN-A11Y-005 | NOT RUN | Dispositivo táctil físico |
| RE-MAN-A11Y-006 | NOT RUN | Comprensión de estados y mensajes |

Comando y evidencia por cada ID en reports/F1.1/validations.json. Sus snapshots de criterios históricos preservan el estado original; el complemento F0.2 registra aceptación humana posterior sin reescribir historia.

## 41. Riesgos

R01–R27 conservados; evidencia nueva para accesibilidad, concurrencia, backups, dependencias, retención y entornos. R28: archivos Excel hostiles/interpretación de tipos. R29: vigencia del plan y revisión semántica. Ambos abiertos con mitigación verificada. Custodia/offsite, identidad productiva y alcance institucional siguen pendientes.

## 42. Desviaciones

Se mantuvieron lanzadores preexistentes en commit separado. Se añadió adaptador WSGI local porque runserver necesita consultar migraciones incluso para una demo sintética. Se normalizan solo casts de texto redundantes y paréntesis de literales/ARRAY al comparar CHECK restaurados, con prueba que distingue cambios reales. npm anterior se retuvo bajo .cache; no se editaron dependencias instaladas. Los hashes de descripciones sustituyen contenido completo en diffs de reportes. No se relajaron reglas de calidad o auditoría.

## 43. Bloqueos y limitaciones

Sin bloqueos técnicos para revisar el catálogo local. Operación real BLOCKED por ausencia deliberada de identidad, autorización y controles productivos de fases futuras. Integración externa BLOCKED: contrato no es integración. Revisión humana, Docker y Ubuntu pendientes. La identidad de quien opera la CLI no se verifica.

## 44. Hash del candidato F1.1

`9b8f295c0f2cd398f8f670c6da26fff946ce6cab`. Se registra después del commit funcional mediante cierre documental separado; no se crea baseline-f1.1.

## 45. Estado final Git

Commit local candidato y posterior cierre exclusivamente documental. Sin remoto, push, publicación ni despliegue. Evidencia de cambios en change-inventory.json; el recibo final local candidate-commit.json registra HEAD y limpieza después del cierre, evitando autorreferencia de hashes.

## 46. Servicios y volúmenes

Servicios del proyecto detenidos al finalizar; volumen astronexus-cmc_postgres-data conservado. Máquina Podman compartida sin detener ni cambiar. Sin down -v, volume rm, system prune ni borrado de bases/backups. final-services.json y persistence.json contienen evidencia.

## 47. Reproducción exacta

Desde la raíz del repositorio; usar .env local excluido de distribución y el proveedor Compose documentado.

```powershell
uv sync --locked
uv run python backend/manage.py run_catalog_demo
```

Abrir http://127.0.0.1:8000/demo/real-estate/ . Ctrl+C detiene la demo. No requiere base encendida.

Para una importación institucional autorizada, usar un archivo propio revisado, nunca el ejemplo sintético:

```powershell
uv run python scripts/compose.py up -d db
$building = '9476dc2e-de16-4b1a-9411-7d7a0e186773'
uv run python backend/manage.py office_template --building $building --output outputs/F1.1/mi-plantilla.xlsx
uv run python backend/manage.py import_offices --building $building --file outputs/F1.1/mi-plantilla.xlsx --dry-run --report reports/F1.1/mi-plan.json
# Revisar mi-plan.json y mi-plan.md antes de aplicar.
uv run python backend/manage.py import_offices --building $building --file outputs/F1.1/mi-plantilla.xlsx --plan reports/F1.1/mi-plan.json --apply --confirm --report reports/F1.1/mi-aplicacion.json
```

El UUID corresponde a esta base local. En otra instalación consultar list_real_estate. El backend ya tiene migraciones/grants aplicados; una instalación nueva debe seguir documentos 19, 20 y 26.

```powershell
uv run pytest
uv run ruff check backend scripts infrastructure tests
uv run ruff format --check backend scripts infrastructure tests
uv run mypy backend scripts infrastructure
uv run python backend/manage.py makemigrations --check --dry-run --settings=config.settings.migration
cd frontend/public-site
npm ci
npm run build
npm run test:unit
```

Playwright usa el Chromium local de .cache/ms-playwright. Con servicios del proyecto detenidos, desde frontend/public-site:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = (Resolve-Path ../../.cache/ms-playwright).Path
npm exec -- playwright test --config=playwright.config.ts
npm exec -- playwright test --config=playwright.catalog.config.ts
```

Las pruebas de restauración generan nuevos dumps y bases aisladas que se conservan. No ejecutar repetidamente sin revisar retención. Las pruebas nuevas de dominio no escriben consultorios oficiales.

## 48. Preparación para F1.2

La base local queda preparada para revisión y aceptación de F1.1 con reservas. Se recomienda revisar el checklist humano, responsables de custodia y límites de operación antes de autorizar F1.2. No se inicia identidad, representación, autenticación, permisos operativos ni integración externa automáticamente.
