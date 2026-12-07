# ADR-017 — Folios institucionales por año local

Estado: adoptado para F2.

Se necesita un identificador humano permanente y único sin reutilización por rebote. El UUID sigue siendo la identidad técnica.

La secuencia es institucional y anual, con año de `America/Mexico_City`, prefijo configurado y número de al menos seis dígitos. La generación, ticket, ciclo inicial y auditoría comparten transacción y bloqueo institucional. Un request_key de creación repetido conserva el mismo ticket si su contenido coincide; contenido distinto produce conflicto.

Consecuencia: las altas concurrentes no duplican folios. El prefijo no se usa como autoridad y cambiarlo no modifica folios existentes. El bloqueo reduce paralelismo institucional; la capacidad debe medirse antes de producción. No se garantiza una secuencia contable sin huecos frente a intervenciones privilegiadas.
