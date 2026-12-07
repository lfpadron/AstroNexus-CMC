# Cierre por vencimiento y recordatorios

`close_expired_tickets` es un comando local explícito, sin tarea programada persistente. Requiere elegir `--dry-run` o `--apply`; aplicar exige `--confirm`. El lote admite de 1 a 1000 tickets, ordenados por límite e identificador. `--institution UUID` restringe la institución.

El proceso selecciona candidatos y, por cada uno, toma el bloqueo institucional y el ticket, vuelve a comprobar estado y límite y registra un cierre `AUTO_TIMEOUT`. Conserva el timestamp de resolución y el deadline; el cierre registra la hora efectiva de ejecución. Ejecuciones simultáneas o repetidas omiten lo ya cerrado sin duplicar ciclos, bitácora o transición. Un fallo interrumpe el lote; los tickets ya comprometidos se conservan y puede repetirse el comando.

El aviso del portal distingue vencimiento de aceptación. Los indicadores y Excel presentan separadamente aceptación explícita y vencimiento sin aceptación. No se envían correos reales.

`refresh_ticket_reminders` genera recordatorios internos mínimos para tickets sin responsable vigente y solicitudes pendientes, con claves de deduplicación. La consulta de alertas vuelve a aplicar visibilidad actual y omite recordatorios de falta de responsable que ya no corresponden. No contiene contraseñas, texto de notas internas ni archivos.

Antes de una automatización operativa se requiere acordar periodicidad, supervisión, identidad de ejecución, alertas de error y política de reintento. Esta fase no instala infraestructura futura. Los comandos y ejemplos seguros para la base sintética están en [operación local](53-local-ticket-operations.md).
