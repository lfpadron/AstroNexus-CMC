# AstroNexus CMC — resultados F2A–F2F

## 1. Resumen ejecutivo

**WARNING: candidato local implementado y validado, listo para revisión del responsable. No está autorizado para producción.** El módulo integra tickets con folio permanente, ciclos de atención y rebote, estados, permisos vigentes, evidencias privadas, supervisión y Excel. Se aprobaron **468 pruebas únicas: 410 Python, 17 Node y 41 Playwright**; 328 históricas y 140 nuevas. No hay fallos finales de regresión. Las ejecuciones fallidas intermedias permanecen conservadas.

La [matriz de validaciones](reports/F2/validations.json) registra 103 criterios PASS, 26 NOT RUN, uno BLOCKED y uno NOT APPLICABLE. El bloqueo corresponde al antimalware efectivo para archivos reales: el sistema los rechaza. Las verificaciones humanas y productivas no se presentan como aprobadas.

## 2. Estado inicial

Se inspeccionaron Git, cambios legítimos, servicios, bases, dumps, claves y documentos antes de editar. Se preservaron 1109 archivos históricos, 35 migraciones, 24 dumps y nueve claves inventariadas inicialmente. La base original contenía 17 consultorios y cero usuarios. Las evidencias no rastreadas de recuperación/demo F1.2 y F1.3 se conservaron. [Inspección inicial](reports/F2/initial-inspection.json).

## 3. Baseline-f1.3

Candidato funcional previo: `d484286d28a55fb18e37011e46628ef32885b5e0`. Cierre aceptado: `91f1d2d205a89c7b8d4dfd09aff9756aa2f689ef`. La etiqueta anotada `baseline-f1.3` apunta al cierre; objeto de etiqueta `f1fdb3d5c853176e5fc720459b96c4a35bc427ea`. [Manifiesto](reports/F2/baseline-manifest.json).

## 4. Aceptación humana F1.3

El mandato reporta aceptación con reservas y revisión visual satisfactoria. Se registran ocho criterios humanos PASS reportados por el responsable y cuatro NOT RUN. No se inventan fecha, dispositivo, navegador ni mediciones. Esta aceptación no se traslada a F2. [Registro separado](reports/F2/f13-acceptance-and-accessibility.json).

## 5. Ratificación DEC-033–047

Ratificadas en el [registro de decisiones](docs/17-decision-register.md), preservando DEC-001–032 y sus contextos históricos. F2A–F2F está autorizada; F3 permanece excluida.

## 6. Ampliación DEC-044

La exportación usa una fila por ciclo, Original/R1/Rn, folio permanente y timestamps completos de transiciones. No agrega columnas por cada rebote ni confunde ciclos con tickets únicos. [Semántica Excel](docs/51-ticket-excel-export.md).

## 7. Interpretaciones técnicas

Bloqueo institucional antes de ticket; intervalos temporales vigentes; aceptación y rebote estrictamente antes del deadline; cierre automático desde la frontera. El esquema de exportación rechaza límites en lugar de truncar. Los ADR 016–022 documentan estas decisiones técnicas sin atribuir nuevas decisiones institucionales al responsable.

## 8. Arquitectura

Monolito modular Django/PostgreSQL, portal privado y API interna `/api/v1/tickets/`. Formularios y API comparten autorización y comandos. El sitio Astro conserva independencia. No se incorporaron colas, scheduler, Celery, Redis ni servicios externos. [Arquitectura y contrato API](docs/45-ticket-architecture.md).

## 9. Modelo de dominio

Ticket permanente, ciclos encadenados, transiciones secuenciadas, asignaciones históricas, bitácora, solicitudes de información, relaciones, alertas, mandatos y evidencias temporales/publicadas. Las referencias institucionales y hechos inmutables tienen controles PostgreSQL.

## 10. Catálogo de áreas

Áreas configurables con estado, orden y personal vigente. La desactivación exige resolver o transferir pendientes; no borra historia. El catálogo sintético no constituye catálogo institucional aprobado.

## 11. Folios

UUID permanente separado del folio `CMC-año-secuencia`. Año calculado en México y secuencia transaccional. Se probaron duplicidad de envío, folios concurrentes y cruce de año local. El folio no cambia al rebotar.

## 12. Creación

Entrada validada, confirmación explícita y clave de idempotencia. Actor e institución proceden de sesión; título, descripción original y fotografía de ubicación/autorización se conservan. El servidor rechaza estados, actores y campos arbitrarios del cliente.

## 13. Ubicaciones

Consultorio, piso, torre, área común o general. Las referencias deben estar autorizadas, pertenecer a la institución y ser utilizables. La desactivación de ubicación participa en el bloqueo institucional para impedir creación concurrente sobre una referencia recién desactivada.

## 14. Máquina de estados

Abierto, en atención, atendido, cerrado y cancelado. Comandos explícitos y versión optimista; cerrado/cancelado terminales. Las guardas SQL comprueban coherencia entre ticket, ciclo y transiciones. [Estados](docs/46-ticket-state-machine.md) y [validación](reports/F2/ticket-state-machine.json).

## 15. Ciclos y rebotes

R0 original; cada rechazo válido genera Rn con referencia al anterior. Se conservaron 20 rebotes en un ticket: 21 ciclos, 44 transiciones y un solo folio. Resoluciones anteriores no se reescriben. [Ciclos](reports/F2/ticket-cycle-validation.json).

## 16. Timestamps

UTC persistido, presentación `America/Mexico_City`, secuencia explícita para hechos con timestamps iguales. Se probaron deadline −1 μs, exacto y +1 μs; vencimiento natural de nombramiento y cierre ejecutado tarde. El cierre conserva la hora real de ejecución.

## 17. Asignaciones

Toma por personal habilitado, asignación/reasignación autorizada, un responsable principal vigente y fin histórico del anterior. Se comprueban cuenta, membresía, rol, área y personal al actuar. Una asignación revocada no concede acceso residual.

## 18. Transferencias

Cambian área con motivo, conservan estado/ciclo y terminan asignación anterior. La nueva área recibe un pendiente de toma visible. Las carreras contra avance y resolución se ejecutaron en ambos órdenes.

## 19. Prioridades

Baja, normal, alta y crítica; reclasificación autorizada con motivo y auditoría. Prioridad crítica no implica SLA, despacho de emergencia ni evaluación automática de personal.

## 20. Bitácora

Información visible y notas internas separadas; registros de solo adición. La exportación ordinaria excluye notas internas. Su exportación expresa necesita una facultad adicional y acceso interno a cada ticket.

## 21. Información adicional

Solicitud explícita, respuesta atribuida y conclusión expresa. No se edita la descripción original, no se admite respuesta ajena ni repetida y no se resuelve mientras queden solicitudes pendientes.

## 22. Resolución

Responsable autorizado registra solución. Se exige atención válida, información concluida y estado compatible. Se establece deadline desde esa resolución; personal ordinario y supervisor sin facultad operativa no pueden resolver.

## 23. Rebote

Rechazo motivado anterior al deadline, nuevo ciclo, historial previo intacto. No existe máximo funcional de rebotes; los límites de consulta/exportación siguen aplicando. Carreras de doble rebote, cierre manual y automático conservan un único resultado coherente.

## 24. Cierre manual

Aceptación expresa del solicitante o representante vigente autorizado antes del deadline. `MANUAL_ACCEPTANCE` se distingue de cierre por vencimiento. Fecha definitiva solo en el ciclo final.

## 25. Cierre automático

Comando local con simulación, límite, `--apply --confirm` e idempotencia. Deadline de cinco días naturales, cierre con hora real y tipo `AUTO_TIMEOUT`; no significa satisfacción. Se ejecutaron 97 cierres sintéticos en 7.891 s y repeticiones sin cambios. No se instaló scheduler. [Validación](reports/F2/automatic-close-validation.json).

## 26. Cancelación

Solicitante puede cancelar antes de atención; después requiere facultad específica de coordinación y motivo. Conserva historia y termina asignación. Se probaron carreras contra toma y resolución.

## 27. Relaciones

Relacionado, duplicado y recurrencia son vínculos explícitos; no fusionan ni eliminan tickets ni amplían acceso. El destino debe ser visible; se rechazan duplicados incompatibles y alteración de origen terminal.

## 28. Autorización

Denegación predeterminada, separación entre administración técnica y negocio, permisos comprobados en servidor. Nueve perfiles se contrastaron mediante respuestas API reales, con pruebas adicionales de acciones, exportación y archivos. [Matriz de permisos](reports/F2/permission-matrix.json).

## 29. Representación

Actor real distinto del sujeto representado, facultades expresas de tickets, vigencia y ámbito. Mandatos personales admiten persona sin cuenta. La propiedad nueva no hereda tickets históricos del creador anterior.

## 30. Revocación

Cuenta, membresía, rol, personal, representación y nombramiento se revalidan dentro de la operación después de adquirir bloqueo. Se probaron revocaciones concurrentes y caducidad natural; lectura histórica del creador no equivale a permiso de actuación representativa.

## 31. Evidencias

JPEG, PNG, WebP y PDF estructuralmente validados y acotados; imágenes saneadas y PDF activo/cifrado rechazado. Entre uno y cinco archivos de 10 MiB, límite acumulado predeterminado 100 MiB por ticket. **Sin antimalware efectivo, archivos reales bloqueados.** Solo bytes sintéticos conocidos con doble habilitación de entorno/base. [Seguridad de adjuntos](reports/F2/attachment-security.json).

## 32. Privacidad

Original y copia saneada cifrados fuera de rutas públicas; descarga autorizada actual, sin caché, CSP restrictiva y nombres controlados. Notas/evidencias internas no se muestran al solicitante. No se recopilan pacientes ni se implementa expediente clínico.

## 33. Consistencia de almacenamiento

Temporal de un uso, actor/ciclo/visibilidad vinculados, hashes y caducidad. La publicación y auditoría son atómicas en DB sin mover bytes después del commit. Se probó fallo previo con huérfanos inaccesibles y fallo de respuesta posterior a commit real, comprobado desde otra conexión. Reconciliación de solo lectura; sin limpieza automática.

## 34. AstroTrace

Eventos de dominio, actor, correlación y contexto institucional; contenido libre y archivos excluidos. Exportación registra conteos/hash y filtros normalizados en eventos correlacionados, conservando máximo de 512 bytes por metadato. Las migraciones nuevas mantienen controles anteriores y se probaron con SQL directo.

## 35. Seguridad PostgreSQL

Rol de migración separado del rol de operación. Se rechazaron UPDATE, DELETE y TRUNCATE sobre historia con el usuario runtime real. Las guardas no garantizan inviolabilidad frente a operadores privilegiados. [Prueba runtime](reports/F2/runs/20261207T062759Z-b52aceab/runtime-ticket-privileges.json).

## 36. Portal

Creación, detalle con ciclos, comandos por estado/permiso, mensajes asociados a campos, confirmaciones y descarga privada. Interfaces en español de México con tokens institucionales. La URL de demostración es `http://127.0.0.1:8001/portal/login/` después de iniciar su servidor.

## 37. Bandejas

Mis tickets, área, pendientes sin responsable y vistas autorizadas. Filtros comunes con paginación, estados vacíos y errores explícitos. La paginación API admite máximo 100; portal usa páginas acotadas.

## 38. Supervisión

Permiso explícito y nombramiento vigente cuando depende del comité. Indicadores y exportación no conceden automáticamente operación. El administrador técnico no obtiene acceso global a tickets por administrar cuentas.

## 39. Alertas

Alertas internas mínimas y recordatorios explícitos deduplicados; se revalida visibilidad antes de mostrarlos. No se enviaron correos, push ni mensajes externos. La operación futura requiere programar y supervisar los comandos autorizados.

## 40. Exportación Excel

Tres hojas: **Incidentes y rebotes**, **Transiciones** y **Parámetros**; fechas locales tipadas, UTC ISO 8601 como texto, filtros, encabezados y paneles inmovilizados. Límite 5000 tickets, 100000 filas de historial y 25 MiB; rechazo explícito sin truncar. Se reabrió el ejemplo de 500 tickets/670 ciclos y el archivo de 5000 tickets/5170 ciclos. El caso de 20 rebotes conserva 22 columnas y cero fórmulas. [Ejemplo](outputs/F2/ejemplo-sintetico-incidentes-y-rebotes.xlsx), [validación](reports/F2/export-validation.json).

## 41. Selector inmobiliario

Componente reutilizado con identificador, descripción, torre y piso; búsqueda normalizada, filtros, páginas de 25, selección persistente visible y retiro explícito. No incluye seleccionar todo. Se probó con 250 opciones, cambios de filtros/páginas y 320 px. Conserva un control HTML funcional sin depender exclusivamente de JavaScript.

## 42. API

Colección/detalle/historial, comandos, indicadores, alertas, evidencias y exportación confirmada. Sesión y CSRF, campos cerrados, errores 400/403/409 y respuestas privadas sin caché. [Contrato y ejemplo de resolución](docs/45-ticket-architecture.md#contrato-interno-rest-v1). No se implementan aplicaciones móviles ni PWA.

## 43. Accesibilidad automática

41 pruebas Playwright únicas, siete nuevas F2; axe, teclado, foco, reflujo 320 px, texto 200%, movimiento reducido, estados y errores. Las 38 capturas de entrega incluyen cuatro vistas Excel. [Manifiesto visual](reports/F2/screenshots-manifest.json). Esta evidencia técnica no certifica por sí sola WCAG 2.2 AA.

## 44. Accesibilidad humana pendiente

Los quince criterios F2-A11Y-MAN-001–015 permanecen NOT RUN. Incluyen lector de pantalla, dispositivo táctil, comprensión de estados/rebotes/cierre automático, evidencias, selector y emergencias. [Lista de revisión humana](reports/F2/manual-accessibility-checklist.md).

## 45. Pruebas históricas

Se conservaron y ejecutaron los 328 IDs anteriores: 277 Python, 17 Node y 34 Playwright. Una preparación del rol OWNER en una prueba histórica usa `get_or_create` por el nuevo catálogo de permisos; sus aserciones se mantienen. Las regresiones de identidad y relaciones utilizaron copias separadas de las demostraciones aceptadas.

## 46. Pruebas nuevas

140 IDs nuevos: 133 Python y siete Playwright. La última suite completa terminó con **410 PASS en 937.54 s**; Node 17 PASS y navegador 41 PASS únicos. Fallos previos conservados: fixture de rol existente, contraseña runtime de prueba, localizador ambiguo, condición de PostgreSQL detenido y carreras corregidas. Ninguna regla se desactivó para aprobar.

## 47. Cobertura de líneas

**94.6630%: 6953/7345 líneas ejecutables cubiertas.** Exclusiones históricas de configuración declarativa, inicializadores y migraciones; los controles de estas últimas tienen pruebas PostgreSQL directas. Dependencias, cachés y artefactos no son código propio. [Cobertura](reports/F2/coverage-summary.json).

## 48. Cobertura de ramas

**81.9457%: 1811/2210 ramas**; 359 ramas parciales y 399 arcos no cubiertos. Cobertura combinada **91.7216%**, superior a la puerta conservada de 90%. La cifra de líneas no se presenta como cobertura de ramas.

## 49. Concurrencia

**24 escenarios nuevos, 48 ejecuciones**, dos sesiones PostgreSQL distintas y bloqueo observado. Incluyen folios/envíos, toma/asignación, transferencias, resolución/rebote/cierre/cancelación, revocación, desactivación, archivos, exportación y fallo de auditoría. Ambos órdenes controlados no equivalen a todas las intercalaciones posibles. [Resultados](reports/F2/concurrency-results.json).

## 50. Rendimiento

Demostración base: 500 tickets, 670 ciclos, 1887 transiciones, 252 consultorios, 401 personas, 31 personas morales y 18 usuarios sintéticos. La prueba de navegador añadió posteriormente un ticket cancelado. La medición ampliada utilizó otra copia hasta 5000 tickets.

| Operación | 500 tickets: mediana | 5000 tickets: mediana | SQL máximo |
|---|---:|---:|---:|
| Bandeja personal | 0.099 s | 0.158 s | 13 |
| Indicadores globales | 0.839 s | 3.722 s | 22 |
| Exportación | 5.549 s | 24.728 s | 57 |

Tres rondas por lectura/exportación. Creación mediana 0.116 s, toma 0.236 s, resolución 0.209 s y rebote 0.232 s en el escenario base. Exportación ampliada máxima 26.821 s. [Mediciones completas](reports/F2/performance.json). Son resultados locales sin compromiso SLA ni certificación productiva.

## 51. Memoria

Pico RSS muestreado de exportación ampliada **403255296 bytes (384.57 MiB)**. El historial se materializa en memoria y la exportación mantiene bloqueo institucional. El equipo reportó 16 CPU lógicas y 14870306816 bytes de RAM. El RSS mide Python, no el consumo conjunto de Podman/PostgreSQL/navegador. La primera tentativa de carga se detuvo por memoria libre; se reanudó tras superar la comprobación y se completó.

## 52. Dependencias

`uv sync --locked`, Ruff, formato, mypy, checks Django/migraciones, Node, Astro, inspección estática, Compose y auditorías aprobados. Se incorporó pypdf 6.21.4 con lockfile para validación PDF; 79 paquetes Python resueltos. Las auditorías ejecutadas no reportaron vulnerabilidades conocidas. Una advertencia de obsolescencia en el fixture PDF activo queda visible; no se silenció. Sin instalaciones globales ni cambios a dependencias instaladas.

## 53. Respaldos

Respaldo inicial de base original y restauraciones aisladas, además de DB/clave/archivos de la demostración F2. Dumps privados permanecen fuera de distribución. Hashes y rutas están en [retención](reports/F2/retention-inventory.json), sin valores secretos.

## 54. Restauración

PASS en destino nuevo `restore_check_27490fc6dbc84603b16a3d5acd39dfc5`: comparación de tablas, esquema, privilegios, hashes privados, clave, login con MFA, descarga y exportación posterior. Fuente quiescente; no se restauró sobre origen. [Restauración ejecutada](reports/F2/restore-validation.json). La prueba se realizó en el mismo equipo.

## 55. Retención

Inventario final: **53 bases, 28 dumps y 15 claves**, con directorios privados conservados. Ninguna limpieza, borrado de volumen, base, archivo o clave. Los candidatos documentales de limpieza no constituyen autorización para eliminarlos. Política institucional de retención pendiente.

## 56. Custodia

La clave necesaria se copió junto con los archivos sintéticos para restaurar correctamente. Esto no acredita custodia independiente, sitio alterno ni recuperación ante pérdida total del equipo. Esas verificaciones permanecen NOT RUN.

## 57. Preservación histórica

**1177 huellas verificadas sin discrepancia.** Todas las tablas de negocio originales y las 54 filas iniciales de auditoría permanecen idénticas. Las dos ejecuciones de la prueba histórica de infraestructura añadieron sendos `foundation.checked`; ahora hay 56 eventos. La comparación por ID contra la restauración inicial comprobó que no se modificaron filas anteriores. No se afirma igualdad total de la base ni se eliminan los eventos. [Integridad](reports/F2/integrity-check.json).

## 58. Matriz de aceptación

Cada criterio incluye ID, requisito, esperado, observado, estado, comando, evidencia e IDs de pruebas. Numeración ajustada a comprobaciones reales, conforme al mandato. Resultado: **103 PASS, 26 NOT RUN, 1 BLOCKED, 1 NOT APPLICABLE**. [Matriz completa](reports/F2/validations.json). Los resultados anteriores se preservan con su historial de ejecuciones.

## 59. Riesgos

R01–R47 preservados; R48–R68 añaden ciclos, revocación, archivos, privacidad, Excel, memoria, cierre automático, accesibilidad, custodia, datos clínicos, duplicidad, asignación y uso incorrecto de indicadores. Todos conservan riesgo residual y responsable propuesto; ninguno se cierra automáticamente por pruebas. [Registro](docs/14-risk-register.md).

## 60. Desviaciones

Se mantuvo el efecto documentado de la prueba histórica que agrega eventos de fundamento en la base de desarrollo; no hubo datos de tickets ni migraciones F2 sobre esa base. Se corrigió la desactivación inmobiliaria para participar en el bloqueo institucional al descubrir una carrera real. El selector relacionado muestra folios/títulos autorizados y el filtro de consultorio reutiliza el componente accesible. Las capturas Excel se generaron mediante importación/render de solo lectura del XLSX real.

## 61. Bloqueos

Operación real y publicación bloqueadas: antimalware efectivo, HTTPS/HSTS/cookies/DEBUG productivos, Docker/Ubuntu independiente, scanner OCI, custodia externa, política de retención, aviso de privacidad, canales de emergencia, áreas oficiales, capacidad/disponibilidad, programación operativa, correo productivo y revisiones humanas. La configuración local no cierra esos pendientes.

## 62. Hash candidato

Candidato funcional F2: **`73890ddf179149daf5601c74711fc6d9635ad2d0`**. Commit local de 104 archivos; el cierre documental se realiza después y no intenta contener su propio hash. Las cinco migraciones nuevas generadas con CRLF se normalizaron a LF después de la regresión, comprobando AST idéntico; las migraciones históricas no se tocaron.

## 63. Estado Git

Commits locales sin push. `baseline-f1.3` preservada; **no se crea baseline-f2**. El hash del cierre documental se obtiene con `git log -1 --format=%H -- results-F2.md`. Las dos carpetas históricas no rastreadas de F1.2/F1.3 se mantienen fuera del commit F2. Los archivos privados, .env, cachés, dumps y dependencias quedan excluidos.

## 64. Estado de servicios

Backend, sitio y DB del proyecto detenidos. Puertos **8000, 8001, 4321 y 55432 cerrados**; volúmenes conservados y máquina Podman compartida sin detener. [Cierre operativo](reports/F2/operations-close.json).

## 65. Instrucciones de reproducción

Desde la raíz en PowerShell:

```powershell
podman machine inspect astrogatolabs --format '{{.State}}'
# Solo si está detenida:
podman machine start astrogatolabs
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python scripts/compose.py up -d db
uv run python tests/run_ticket_demo.py
```

Abrir [portal de demostración](http://127.0.0.1:8001/portal/login/). La copia ya preparada está indicada en `.cache/f2-active-demo.json`. Credenciales y secretos MFA sintéticos se consultan únicamente en el archivo privado `browser-ticket-fixture.json` de su directorio; no están en este informe ni en Git. Para preparar una copia nueva, ejecutar `uv run python tests/prepare_ticket_demo.py` antes del servidor, con el servidor F1.3 detenido.

La [guía completa PowerShell](docs/53-local-ticket-operations.md) describe perfiles, creación/toma/avance, solicitud/respuesta, resolución/R1/R2, cierre, simulación automática sin esperar días, exportación, comité, revocación, pruebas y restauración. Al terminar, Ctrl+C en la demostración y `uv run python scripts/compose.py stop`.

## 66. Preparación para F3

**F3 no iniciada.** Este candidato entrega fundamentos y reservas para revisión; no implementa gestión documental institucional, IA, PWA, móviles, acceso físico ni publicación. Aceptación de F2, etiqueta baseline-f2 y cualquier fase posterior requieren autorización expresa.

AstroNexus — Conecta personas. Organiza espacios. Preserva la historia.
