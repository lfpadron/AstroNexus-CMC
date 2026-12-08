# Criterios y trazabilidad

Estados de ejecución: PASS, FAIL, BLOCKED, NOT RUN, NOT APPLICABLE. El informe raíz y `reports/validations.json` contienen cada ID, tipo, comando/evidencia y observaciones. Esta tabla especifica lo que se valida; no declara resultados.

| IDs | Criterios | Módulo | Evidencia/prueba |
|---|---|---|---|
| ENV-001/002 | Reconstrucción uv y lock consistente | M00 | uv sync --locked; uv lock --check |
| ENV-003 | npm ci reconstruye | M01 | npm ci + build |
| ENV-004/005 | Rutas portables y herramientas registradas | M00 | Revisión de fuentes/versiones |
| CTR-001/002/003/004 | Compose válido, imágenes construidas, servicios inician, health checks | M00 | config/build/up/ps/health |
| CTR-005/006 | Persistencia y parada conservan datos | M00 | Conteo antes/después de down/up |
| CTR-007/008 | No privilegiados; Docker validado o pendiente explícito | M00 | inspect campos limitados; motor reportado |
| DB-001/002/003 | PostgreSQL, migraciones vacías y consistentes | M00 | pytest DB, migrate, makemigrations --check |
| DB-004/005 | Timestamps con zona y DB test separada | M00 | test_DB/test_AUD; no SQLite |
| SEC-001/002/003 | Sin secretos distribuidos; prod DEBUG false; config requerida | M00 | Revisión, check --deploy, test_SEC_003 |
| SEC-004/005 | Salud sin datos internos y sin registro público | M00/M02 | test_SEC_004/005 |
| SEC-006/007 | Usuario personalizado y UUID independiente de correo | M02 | test_SEC_006/007 |
| SEC-008/009 | Mínimo privilegio y revisión dependencias | M00 | DB permisos, DenyAll, pip-audit/npm audit |
| AUD-001/002/003/004/005 | Creación, UUID, UTC, correlación, metadatos | M00 | test_AUD_001_005 |
| AUD-006/007/008 | Secretos rechazados, no modificación, límites documentados | M00 | bulk/SQL/instance tests; 11-astrotrace |
| A11Y-001/002 | HTML semántico e idioma | M01 | Playwright/axe |
| A11Y-003/004/005 | Teclado, foco y salto | M01 | Secuencia real de teclas Playwright |
| A11Y-006/007/008/009 | Contraste, reflujo, movimiento y axe | M01 | viewport 320, texto 200%, axe |
| A11Y-010 | Checklist humano disponible | Transversal | 18-accessibility; ejecución humana separada |
| BAK-001/002/003/004 | Dump, restore aislado, integridad sintética, origen intacto | M00 | backup.json y test de operaciones |
| DOC-001/002/003/004 | Alcance, arquitectura, decisiones, riesgos | Todos | Revisión documental 00–17 |
| DOC-005/006/007/008 | Criterios, reproducción, roadmap, AGENTS | Todos | Revisión documental 15–20, AGENTS |

## Trazabilidad de requisitos futuros

| Requisito estable | Módulo/fase | Prueba futura | Decisión |
|---|---|---|---|
| IDN-001 Invitación 72h/un uso | M02/F1.2 | expiración límite, doble consumo concurrente, revocación, enumeración | Aprobado |
| IDN-002 Máximo tres admins/MFA | M02/F1.2 | cuatro altas concurrentes, reactivación, recuperación, bypass MFA | Aprobado |
| IDN-003 Contactos/perfiles múltiples | M02/F1.2 | quinto adicional rechazado, flags de aviso, médico/no médico/admin | Aprobado |
| REA-001 Jerarquía/inactividad efectiva | M03/F1.1 | desactivar/reactivar ancestro sin alterar hijos, impedir asignación | Aprobado |
| REA-002 Importación/relaciones temporales | M03/F1.1–1.3 | errores por fila, duplicados, replay lote, solapamiento; varios representantes con cuentas personales y atribución individual | DEC-009 aprobada; DEC-010 aprobada condicionada a integración validada/autorizada |
| TKT-001 Transiciones y permisos | M04/F2 | cada arco y actor denegado; representación | Aprobado |
| TKT-002 Cinco días/rebote/concurrencia | M04/F2 | límites zona, job concurrente, idempotencia, nuevo ciclo | DEC-005; detalle hora pendiente |
| DOCU-001 Inmutabilidad/audiencias | M05/F3 | reemplazo rechazado, histórico BOLA, finanzas sin bypass; revocados fuera de vista ordinaria, excepciones autorizadas | DEC-003/006/011 aprobadas |
| READ-001 Lectura por versión | M05/F3 | cuatro eventos diferenciados; versión nueva sin herencia; snapshot de todos los consultorios sin selección obligatoria; deduplicación de personas | DEC-007/008 aprobadas |
| CAL-001 IA con revisión | M06/F4 | fecha ausente, ambigüedad, caída IA, injection, audiencia | Aprobado |
| NTF-001 Notificación autorizada | M07/F5 | revocación entre enqueue/send, destinatario incorrecto, replay | Aprobado |
| KPI-001 Indicadores autorizados | M08/F5 | denominador, permisos y datos demo separados | Aprobado |
| PWA-001 Cache privada y logout | M09/F6 | revocación, expiración, borrado y offline | Aprobado |
| MOB-001 API compartida | M10/F7 | contratos Android/iOS, accesibilidad, revocación | Aprobado |
| TEN-001 Segunda institución | Transversal | BOLA, exports/jobs/storage/cache cruzados, backup | Gate obligatorio |

No ejecutar pruebas futuras ficticias ni contabilizarlas como aprobadas.

## Corte F0.2

Resultados actuales, comandos y evidencias por ID en `reports/F0.2/validations.json`. Los criterios históricos permanecen arriba y en su reporte original. La siguiente tabla refleja alcance automatizado/documental; las seis verificaciones humanas se mantienen separadas.

| ID | Criterio | Estado F0.2 |
|---|---|---|
| GIT-001 | Estado inicial del repositorio inspeccionado. | PASS |
| GIT-002 | Archivos versionables identificados. | PASS |
| GIT-003 | Secretos y artefactos privados excluidos. | PASS |
| GIT-004 | Línea base F0.1 establecida mediante commit local verificable. | PASS |
| GIT-005 | Etiqueta anotada `baseline-f0.1` creada o situación excepcional documentada. | PASS |
| GIT-006 | Informe histórico preservado. | PASS |
| GIT-007 | Evidencias históricas preservadas. | PASS |
| GIT-008 | Manifiesto de integridad generado. | PASS |
| GIT-009 | Ausencia de publicación remota. | PASS |
| GIT-010 | DEC-007 a DEC-011 ratificadas documentalmente. | PASS |
| GIT-011 | Cambios de ratificación separados de la línea base histórica. | PASS |
| GIT-012 | Estado Git reproducible y documentado. | PASS |
| RET-001 | Inventario de dumps y restauraciones generado. | PASS |
| RET-002 | Política preliminar de retención documentada. | PASS |
| RET-003 | Ausencia de operaciones destructivas. | PASS |
| HP-001 | Home page institucional construido con Astro. | PASS |
| HP-002 | Identidad institucional configurable. | PASS |
| HP-003 | Soporte para logotipo y fotografías autorizadas. | PASS |
| HP-004 | Información institucional y contacto configurables. | PASS |
| HP-005 | Botón «Médicos y propietarios» funcional. | PASS |
| HP-006 | Enlace «Acceso administrativo» funcional. | PASS |
| HP-007 | Ruta de aviso de privacidad disponible. | PASS |
| HP-008 | Diseño responsivo. | PASS |
| HP-009 | Portal independiente de Django y PostgreSQL. | PASS |
| HP-010 | Pruebas automatizadas de navegación y accesibilidad. | PASS |
| HP-011 | Componentes preparados para evolución hacia AstroNexus. | PASS |
| HP-012 | Guía de sustitución de contenido institucional. | PASS |
| HP-013 | Página 404 accesible. | PASS |
| HP-014 | Ausencia de información institucional inventada. | PASS |
| HP-015 | Marcadores provisionales identificados. | PASS |
| HP-016 | Configuración institucional validable. | PASS |
| HP-017 | Modalidad DEMO funcional. | PASS |
| HP-018 | Validación de preparación para publicación. | PASS |
| HP-019 | Ausencia de formularios de captura de datos personales. | PASS |
| HP-020 | Ausencia de publicidad médica no autorizada. | PASS |
| HP-021 | Ausencia de dependencias externas durante navegación ordinaria. | PASS |
| HP-022 | Metadatos y directivas de no indexación en DEMO. | PASS |
| HP-023 | Capturas representativas generadas. | PASS |
| HP-024 | Ausencia de despliegue remoto. | PASS |
| HP-A11Y-001 | HTML semántico y landmarks. | PASS |
| HP-A11Y-002 | Idioma y títulos correctos. | PASS |
| HP-A11Y-003 | Jerarquía de encabezados. | PASS |
| HP-A11Y-004 | Navegación automatizada mediante teclado. | PASS |
| HP-A11Y-005 | Indicadores de foco. | PASS |
| HP-A11Y-006 | Enlace para saltar contenido. | PASS |
| HP-A11Y-007 | Nombres accesibles. | PASS |
| HP-A11Y-008 | Textos alternativos. | PASS |
| HP-A11Y-009 | Contraste automatizado. | PASS |
| HP-A11Y-010 | Ampliación de texto. | PASS |
| HP-A11Y-011 | Reflujo a 320 píxeles CSS. | PASS |
| HP-A11Y-012 | Tamaño de controles. | PASS |
| HP-A11Y-013 | Movimiento reducido. | PASS |
| HP-A11Y-014 | Axe-core en todas las rutas implementadas. | PASS |
| HP-A11Y-015 | Navegación responsiva. | PASS |
| HP-A11Y-016 | Ausencia de trampas de teclado detectables. | PASS |
| HP-A11Y-017 | Checklist humano específico del portal. | PASS |
| MAN-A11Y-001 | Navegación integral exclusivamente con teclado. | NOT RUN |
| MAN-A11Y-002 | Lectura mediante NVDA u otro lector de pantalla. | NOT RUN |
| MAN-A11Y-003 | Ampliación de texto y zoom. | NOT RUN |
| MAN-A11Y-004 | Reflujo y orientación. | NOT RUN |
| MAN-A11Y-005 | Contraste y estados de interacción. | NOT RUN |
| MAN-A11Y-006 | Interacción táctil en dispositivo real. | NOT RUN |

Trazabilidad: GIT → M00/manifest e integridad; RET → M00/inventario y política; HP → M01/componentes, Node y Playwright; HP-A11Y → M01/axe, teclado y capturas; MAN-A11Y → evaluación humana pendiente. DEC-007–011 siguen en módulos/fases futuras, sin implementación.

## Criterios ejecutados F1.1

La matriz completa por ID, estado, comando y evidencia está en `reports/F1.1/validations.json`; no sustituye los reportes históricos. CAT-001…026 cubre modelo/servicios/bootstrap/concurrencia; XLS-001…030, Excel; RE-AUD-001…014, auditoría; RE-API-001…010, API; INT-001…006, contrato; RE-UI-001…019, demostración. OP-RE-001…022 cubre regresión, evidencia histórica, entornos y operación. RE-MAN-A11Y-001…006 conserva revisión humana nueva pendiente.

REA-001 está implementado en F1.1. REA-002 tiene importación implementada; relaciones personales/temporales pertenecen a fases posteriores y no se declaran realizadas. Las 83 pruebas históricas se cuentan una sola vez.


## F1.2 autorizada

Prefijos: IDN, MEM, RBAC, INV, PWD, AUTH, MFA, REC, EMAIL, SES, ADM, DUTY, EMG, ORG, REWEB, XLSWEB, API, AUD, SEC, A11Y, CONC, BAK, REG y OPS. Cada criterio tendrá prueba individual, comando, resultado y evidencia en reports/F1.2/validations.json. Las 140 pruebas anteriores siguen obligatorias. La ratificación documental no acredita ejecución; los controles permanecen NOT RUN hasta verificarse. No se sobrescriben matrices anteriores.


## Avance F1.2 — 6 de diciembre de 2026

La matriz acumulativa F1.2 con IDs estables, pruebas individuales, comandos y evidencia está en reports/F1.2/validations.json. La lista humana F1.2 permanece NOT RUN en manual-accessibility-checklist.md. Los resultados previos no se transfieren automáticamente.

## Implementación documental F3 — actualización autorizada

La aceptación local F3 se conserva por ID en `reports/F3/validations.json`; los resultados individuales permanecen bajo `reports/F3/runs/`. Se exigen regresión acumulativa, concurrencia PostgreSQL, permiso de operación real, versiones exactas e inmutables, ausencia de filtraciones, restore aislado y cobertura combinada ≥90%. PASS local no implica producción. WARNING permite reservas humanas o antimalware real bloqueado únicamente si los archivos no autorizados siguen bloqueados. Un fallo crítico de integridad, autorización, publicación, regresión o recuperación implica FAIL. Todas las revisiones humanas F3 comienzan NOT RUN; no se hereda aceptación F2.
