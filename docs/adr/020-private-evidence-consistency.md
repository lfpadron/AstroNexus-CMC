# ADR-020 — Archivos privados y consistencia con PostgreSQL

Estado: adoptado con reserva antimalware, DEC-036.

El sistema de archivos no participa en la transacción PostgreSQL. Mover un archivo tras el commit podría publicar una referencia cuya entrega falla.

Se escribe original y variante saneada cifrados antes del registro temporal. La publicación consume ese temporal en la misma transacción que entrada, asociación y auditoría, después de comprobar hashes. Los nombres son UUID y la descarga requiere una asociación publicada y permiso vigente. Una respuesta fallida después del commit no vuelve a publicar el temporal.

Consecuencia: rollback o fallo de escritura puede dejar huérfanos privados; la conciliación los inventaría y conserva. No se borra evidencia ni se confunde saneamiento con antivirus. Sin scanner efectivo se rechazan archivos reales; solo bytes sintéticos previamente autorizados por hash pueden pasar en bases de demostración/prueba. La restauración debe reunir dump, clave y archivos privados coherentes.
