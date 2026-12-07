# Exportación de tickets y rebotes

DEC-044 se implementa como exportación `.xlsx` de consulta, sin reimportación. El servidor aplica permiso y ámbito antes de generar el archivo y los comprueba de nuevo antes de entregarlo dentro del bloqueo institucional. El archivo no se escribe en una ruta pública temporal.

| Hoja | Grano y contenido |
|---|---|
| Incidentes y rebotes | Una fila por ciclo; folio repetido, Original/R1/Rn, áreas, prioridad, ubicación, estado actual y resultado del ciclo, fechas y responsable |
| Transiciones | Una fila por transición, ordenada por folio y secuencia, hora local y timestamp UTC ISO 8601, estados, actor institucional, área y motivo |
| Parámetros | Institución, generación, zona, versión, filtros, semántica temporal, ámbito, conteos y advertencia de confidencialidad |

Los filtros seleccionan tickets únicos y luego incluyen **todo su historial**, aunque algunos ciclos o transiciones queden fuera del rango. Los modos temporales son creación, última transición, cierre y cualquier transición. Los días completos se interpretan en México con extremo final exclusivo al día siguiente. Filtrar cualquier transición usa existencia, evitando multiplicar tickets.

Las filas de R0/R1/R2 son consecutivas y conservan el mismo folio. Cierre definitivo y tipo de cierre solo aparecen en el ciclo final. No se crean columnas por rebote. Fechas locales son celdas Excel de fecha, cantidades son numéricas, folios y textos son cadenas literales. Las cadenas que comienzan con `=`, `+`, `-` o `@` no se convierten en fórmulas. Los eventos ausentes quedan vacíos, no en cero ni con fechas inventadas.

La exportación ordinaria excluye notas internas. Una cuarta hoja confidencial solo se habilita con permiso separado y autorización interna para cada ticket. No se incluyen correos, credenciales, cookies, secretos MFA ni bytes de evidencias.

Límites: 5000 tickets, 100000 filas de historial y 25 MiB de archivo. Si se exceden, se pide acotar filtros, sin truncamiento silencioso. El libro se genera con el motor Python `openpyxl` ya usado en F1.1/F1.3, escritura secuencial y formatos tipados; aun así la consulta reúne los historiales seleccionados en memoria. La capacidad productiva no está certificada.

AstroTrace conserva hash del archivo, tickets/ciclos/transiciones y registros de filtros normalizados bajo una correlación por exportación. La búsqueda libre por folio se representa por su hash, evitando contenido arbitrario en auditoría. Los metadatos mantienen el límite de 512 bytes por evento y una lista cerrada validada también en PostgreSQL.

El ejemplo entregado es `outputs/F2/ejemplo-sintetico-incidentes-y-rebotes.xlsx`. Las pruebas reabren el libro y verifican hojas, filas, tipos, formatos, filtros, datos vacíos, veinte rebotes y exclusión de notas; las imágenes de revisión se conservan con la evidencia F2.
