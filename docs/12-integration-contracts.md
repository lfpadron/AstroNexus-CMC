# Contratos preliminares de integración

**Implementado:** `GET|HEAD /api/v1/health/live/` → 200 `{"status":"ok"}` sin DB; `GET|HEAD /api/v1/health/ready/` → 200 o 503 `{"status":"unavailable"}`, consulta esquema de usuario en PostgreSQL. Sin configuración, secretos ni identidad; `Cache-Control: no-store`, `X-Correlation-ID` generado por servidor. Otras rutas de API no existen.

**Propuesto para fases posteriores:** JSON UTF-8, UUID como strings, timestamps RFC 3339 UTC, errores `{code,message,correlation_id,fields?}`, paginación acotada, filtros permitidos, 401/403/404 según política contra enumeración, 409 para conflicto de versión, idempotency key para altas/lotes y control de concurrencia. Documentar OpenAPI al existir recursos reales; no generar rutas ficticias.

| Integración futura | Contrato preliminar | Validación pendiente |
|---|---|---|
| Control de acceso | `external_system`, `external_id`, `institution_id`, `office_id`, `person_id`, vigencia y estado efectivo; tabla explícita de correspondencias | DEC-010 aprobada: AstroNexus maestro solo tras integración completada, validada y autorizada; comparación pendiente, sin integración inmediata |
| Flutter | Misma REST, permisos servidor, tokens revocables y almacenamiento seguro; scopes mínimos | Diseño autenticación móvil, expiración y revocación |
| S3 privado | UUID de objeto, clasificación, tamaño/MIME detectado, checksum, cuarentena; enlaces breves autorizados | Escaneo, antivirus, límites y revocación |
| Asíncrono | Envelope `event_id`, `event_type`, `occurred_at`, `institution_id`, `aggregate_id`, `schema_version`, `correlation_id`; consumidor idempotente | Outbox, reintento, dead-letter y minimización |
| IA | Entrada de versión autorizada, salida estructurada propuesta, sin herramientas privilegiadas | Privacidad, proveedor, trazabilidad y prompt injection |
| Correo/ICS | Referencias a recursos autorizados; no secretos ni archivos confidenciales | Destinatarios, expiración, retención |

No copiar base de datos ni código de otros sistemas. Cambios incompatibles requieren nueva versión y ventana de migración; UUID no se reasignan. Determinar titularidad institucional de cuentas de integraciones antes de contratar.

## Autorización F1.1

Preparar contrato inmobiliario v1 con UUID/códigos de institución, campus, torre y piso; orden de piso; identificador/descripción de consultorio; estados individual/efectivo y updated_at UTC. DEC-012–016 conservan UUID ante renombrados/movimientos. API `/api/v1/real-estate/` denegada durante F1.1, sin consultas públicas operativas. IDs heredados requieren comparación/autorización futura, sin consultar otro proyecto ni sincronizar. DEC-010 sigue condicionada.
