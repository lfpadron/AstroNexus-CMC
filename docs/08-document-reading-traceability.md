# Trazabilidad de lectura — especificación F3

Publicador podrá activar registro mediante checkbox por documento/versionado de política. Datos: usuario UUID, documento, versión, timestamp de servidor, consultorios asociados, tipo de evento y canal. Una nueva versión no hereda confirmaciones.

**DEC-007 pendiente:** distinguir consulta de confirmación explícita de lectura. No equiparar vista, descarga, consulta y confirmación; no usar cualquiera como prueba de comprensión. **DEC-008 pendiente:** conservar todas las vinculaciones vigentes al momento del evento, en vez de reconstruir con relaciones actuales. No fijar estas decisiones en implementación antes de ratificación.

Propuesta: `ReadingEvent` append-only y `ReadingContext` snapshot de UUID de relaciones; confirmación idempotente por usuario/versión/tipo. El alcance final de datos y retención requiere minimización. Informar de registro a usuarios y revisar fundamento de privacidad.

Reportes por usuario, consultorio, piso e institución, con denominador/audiencia y fecha de corte. Contar personas únicas por institución, aun si aparecen en varios consultorios. Una relación terminada no altera informes históricos. Pruebas futuras: nueva versión, doble click concurrente, cambio de ocupación, autorización de histórico, revocación y deduplicación.
