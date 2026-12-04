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
