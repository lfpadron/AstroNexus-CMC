# Auditoría mínima inspirada en AstroTrace

Implementación original; no se asume biblioteca reutilizable ni se copia otro proyecto. `record_event()` inserta `AuditEvent`: UUID, timestamp UTC del servidor PostgreSQL, evento registrado, actor/institución opcionales, tipo y UUID de entidad, correlación UUID y canal. No tiene endpoint de lectura/escritura público.

Metadatos: objeto de máximo 512 bytes en DB, únicamente `outcome` (`success/failure/denied`) y `reason_code` (`baseline/policy/validation`). Eventos permitidos: `foundation.checked`, `security.access_denied`, `identity.created`; los nombres reservados no implican emisión automática de flujos futuros. Canales web/api/system. Tipos system/user. Extender listas requiere migración/revisión y pruebas.

Se rechaza texto libre para impedir contraseñas, tokens, cookies, secretos, contenido clínico, documentos y datos personales innecesarios. Validación en modelo y trigger de inserción: `bulk_create` no debe saltarla. Correlación HTTP generada por servidor y restablecida al terminar, incluso con excepción; encabezados de cliente no controlan logs.

## Garantías reales

- Modelo bloquea cambios/borrado de instancia; trigger PostgreSQL impide UPDATE, DELETE y TRUNCATE, incluyendo consultas masivas.
- Rol operativo recibe SELECT/INSERT en auditoría, sin UPDATE/DELETE/DDL; migrador separado. Trigger fija timestamp de servidor, no del cliente.
- Propietario de tabla puede deshabilitar triggers; superusuario/operador de disco puede alterar datos o copias. No hay firma, blockchain, encadenamiento, WORM ni verificación criptográfica de custodia. La migración de protección es deliberadamente irreversible; no se retira para pruebas.
- UUID históricos sin FK conservan referencia pero no verifican existencia institucional por sí mismos; F1 deberá hacerlo al emitir eventos de negocio.

Auditoría de negocio preserva operaciones de dominio. Eventos de seguridad registran denegaciones relevantes con clasificación mínima. Logs técnicos JSON contienen solo timestamp, nivel, logger, estado y correlación, sin mensajes/excepciones/request; sacrifican detalle diagnóstico para evitar filtraciones en esta base. Retención y acceso operativo a los tres canales deberán aprobarse antes de operación real.

## Extensión F1.1

Migraciones audit 0004/0005 amplían eventos inmobiliarios y canal local_admin preservando migraciones e historia previas. Institución existente y pertenencia de entidad se validan en PostgreSQL solo para eventos nuevos del dominio. Actor humano local no verificado: actor_id nulo; ningún usuario ficticio. Auditoría atómica, append-only, metadatos cerrados de 512 bytes; detalles en documento 29 y ADR-008.

## Implementación documental F3 — actualización autorizada

F3 incorpora hechos de categoría, borrador, revisión, aprobación, programación, publicación, restricción, revocación, verificación de archivo, consulta, descarga, confirmación, exportación y reconstrucción. Mutación y auditoría se serializan; las observaciones del motor persisten aunque falle después el almacenamiento. No se incluyen bytes documentales, texto extraído, contraseñas, cookies ni tokens en los metadatos. Los triggers de contexto documental y controles de solo adición se validan directamente en PostgreSQL; no protegen frente a un operador privilegiado con capacidad de alterar el esquema.


## Trazabilidad F3.1 — Preview 0.1

DEC-063–072 se implementan en `scripts/preview*.py`, `infrastructure/preview/`, settings Preview y navegación efectiva. UX-003 corresponde al orden semántico de prioridades; UX-004/005 a exportación verificada y mensajes recuperables. ADR-028/029 documentan las decisiones técnicas.

Cada ID histórico y nuevo conserva comando, estado e intentos en `reports/F3.1/validations.json`; las matrices de permisos/rutas, las carreras, los lanzadores, los recorridos, la restauración y el checklist humano tienen informes separados. `results-F3.1.md` es el índice de cierre. El criterio de origen idéntico queda FAIL por la desviación de auditoría documentada; no se traslada a F3.1 la aceptación humana de F3.

## Complemento TUI de operación local

`control_tui.bat` y `scripts/control_tui.py` implementan los controles pedidos dentro de F3.1. Los criterios TUI-001–020 cubren estados, errores, pertenencia, imágenes, despacho, exportación privada, teclado, bloqueo y recursos en `tests/test_control_tui.py`. Las ejecuciones reales TUI-LIVE verifican construcción, encendido, apagado, respaldo, conservación de la referencia, apertura solicitada de Excel y pantalla final. Comandos, estados e intentos quedan en el [informe complementario](../reports/F3.1/runs/20261210T043722Z-aa7d56b6/tui-control-report.md); no se sustituyen matrices ni resultados anteriores. LAN segura permanece BLOCKED y aceptación humana de la TUI NOT RUN. ADR-028 y riesgos R96–R100 conservan esos límites.

La modificación autorizada del 9 de diciembre agrega HTTP LAN exclusivamente de prueba y conserva el requisito productivo de HTTPS. TUI-021/022 prueban consulta cada 60 segundos, conservación de controles/selección y descarte de respuestas tardías mientras se permite operar. LAN-001–010 prueban IP/subred, configuración, propiedad del proceso, reenvío real, cierre, conflictos, destino no disponible y separación de settings. El [informe de esta modificación](../reports/F3.1/runs/20261210T054934Z-343cf5c9/network-tui-validation.json) conserva comandos, resultados, cobertura acumulativa e intentos; incluye la confirmación del responsable de apertura desde un dispositivo en la misma red. Las evidencias nuevas se agregan en ejecuciones únicas; no reinterpretan el estado histórico de LAN segura.
