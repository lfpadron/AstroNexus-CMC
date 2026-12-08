# Trazabilidad de lectura — especificación F3

Publicador podrá activar registro mediante checkbox por documento/versionado de política. Datos: usuario UUID, documento, versión, timestamp de servidor, consultorios asociados, tipo de evento y canal. Una nueva versión no hereda confirmaciones.

**DEC-007 aprobada en F0.2:** distinguir visualización de avisos, consulta de documentos, descarga y confirmación explícita de lectura. La confirmación pertenece a una versión y una nueva versión no la hereda. Ningún evento acredita comprensión. **DEC-008 aprobada:** conservar fotografía lógica de todas las vinculaciones vigentes al momento del evento, sin obligar al usuario a elegir consultorio para consultar documentos institucionales. No duplicar personas en totales institucionales. La ratificación documental no autoriza implementación en F0.2.

Propuesta: `ReadingEvent` append-only y `ReadingContext` snapshot de UUID de relaciones; confirmación idempotente por usuario/versión/tipo. El alcance final de datos y retención requiere minimización. Informar de registro a usuarios y revisar fundamento de privacidad.

Reportes por usuario, consultorio, piso e institución, con denominador/audiencia y fecha de corte. Contar personas únicas por institución, aun si aparecen en varios consultorios. Una relación terminada no altera informes históricos. Pruebas futuras: nueva versión, doble click concurrente, cambio de ocupación, autorización de histórico, revocación y deduplicación.

## Implementación documental F3 — actualización autorizada

La implementación F3 registra entrega efectiva y confirmación explícita separadamente. GET de metadatos no crea lectura. Abrir o descargar no confirma; una confirmación exige entrega previa de esa misma versión por la misma persona. Los destinatarios actuales se recalculan y los anteriores se conservan como historia. Los indicadores no prueban comprensión ni constituyen firma legal. Véanse [lectura](61-document-reading.md) y [Excel](66-document-excel.md).
