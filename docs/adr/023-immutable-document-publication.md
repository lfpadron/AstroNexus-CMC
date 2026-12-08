# ADR-023 — Publicación documental inmutable y revisión exacta

Estado: interpretación técnica F3 de DEC-048–053, sin nueva decisión institucional.

Se separan documento permanente, borrador mutable por estado, revisiones de solo adición y versiones publicadas inmutables. La aprobación corresponde a un hash de revisión, incluidos política, audiencia y referencias de archivo; no se aprueba un título ambiguo ni una futura edición. El periodo pertenece al documento, mientras la vigencia pertenece a la versión.

Publicación, consumo de archivos, lectura configurada, audiencia, destinatarios originales, proyección y AstroTrace se confirman juntos. La cadena se comprueba bajo bloqueo institucional y con control de revisión. Una revisión preparada contra una versión previa diferente se rechaza. Las restricciones SQL complementan los servicios y los privilegios de operación.

Consecuencias: hay más registros históricos y un índice reconstruible. Una corrección exige una versión nueva, no UPDATE de bytes publicados. La revocación no restaura automáticamente una versión anterior. Los archivos escritos antes de una transacción fallida pueden quedar huérfanos cifrados y se conservan para conciliación.
