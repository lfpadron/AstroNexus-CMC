# Arquitectura documental F3

Implementación local del mandato F3A–F3G, posterior a `baseline-f2`. La aprobación institucional de F3 y la operación con archivos reales permanecen separadas de las pruebas sintéticas. No se incorpora F4.

`apps.documents` contiene dominio, autorización de audiencias, servicios de transición, archivos, lectura, búsqueda, reportes, formularios y REST. `apps.file_security` proporciona el contrato de escaneo compartido con tickets. Ambos viven en el monolito Django, con PostgreSQL real. El sitio Astro sigue siendo independiente. No se incorporan colas, Redis, almacenamiento S3, OCR ni servicios de IA.

Las vistas y API delegan mutaciones en servicios. Se requieren cuenta, sesión, pertenencia, permiso y ámbito vigentes. La lectura de metadatos se serializa por institución; las operaciones costosas de descifrado, análisis y creación de Excel se realizan fuera del bloqueo cuando es posible, con una comprobación final antes de entregar o publicar. No se mantiene una caché global de permisos.

La unidad de publicación incluye versión, archivos consumidos, política, audiencia, requisitos de lectura, destinatarios iniciales, proyección de búsqueda y AstroTrace en la misma transacción. Los archivos cifrados preceden a la transacción: si esta falla pueden quedar huérfanos privados, inventariados y retenidos. No se promete atomicidad distribuida entre disco y PostgreSQL.

Las guardas SQL y los privilegios del rol de operación complementan las comprobaciones Python. Los registros históricos son de solo adición. Esto no representa inviolabilidad frente a un operador privilegiado de PostgreSQL, del host o de las claves.

Consultar [modelo](57-document-domain.md), [audiencias](60-document-audiences.md), [antimalware](63-local-antimalware.md) y [operación](68-local-document-operations.md). Los resultados ejecutados pertenecen a `reports/F3/runs/`; el informe de cierre identifica cuáles son definitivos.
