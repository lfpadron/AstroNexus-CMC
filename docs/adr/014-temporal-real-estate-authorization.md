# ADR-014 — Relaciones temporales y autorización inmobiliaria

Estado: adoptado para F1.3, 6 de diciembre de 2026. Implementa DEC-025 y DEC-027–032.

Los periodos son UTC y semiabiertos `[inicio, fin)`, presentados en America/Mexico_City. El padrón admite hechos históricos con motivo y fecha de registro; esto no autoriza operaciones pasadas. Identidad institucional, referencia, participantes y consultorio de una relación son inmutables. Las correcciones explícitas conservan el UUID y registran hashes de antes/después; no eliminan historial de auditoría. Una cancelación no se revierte: requiere una nueva relación.

Los servicios adquieren bloqueos de institución y usuario antes de los del catálogo. PostgreSQL comprueba referencias institucionales, intervalos incompatibles y suma de porcentajes informados en cada frontera temporal. Un porcentaje desconocido permanece nulo y no se reparte. OWNER_OCCUPANT exige titularidad personal durante todo su periodo: antes de acortar esa titularidad debe corregirse explícitamente la ocupación dependiente.

La representación requiere facultades de catálogo cerrado y ámbito ALL o SELECTED explícito; nunca se interpreta un campo vacío como todos. El acceso derivado se intersecta en cada operación con titularidad vigente de la persona moral. Finalizar una titularidad elimina ese origen de acceso sin suprimir otros orígenes válidos.

Los permisos funcionales, las relaciones inmobiliarias y el acceso físico son autoridades diferentes. La resolución une orígenes vigentes y devuelve consultorios sin duplicarlos. Un inmueble inactivo puede aparecer como no disponible en la consulta de su titular; no concede operación ni permite nuevas ocupaciones operativas. El comité requiere rol, concesión y nombramiento vigente; otros roles y permisos propios permanecen independientes. No se trasladan al comité los límites de administradores.

Las correcciones conservan además una revisión privada estructurada con periodo, estado, porcentaje y facultades/ámbito anteriores y posteriores, motivo y actor. RelationshipRevision tiene claves foráneas reales a la relación, admite un solo sujeto y rechaza UPDATE, DELETE y TRUNCATE; ejecución solo dispone de SELECT/INSERT. Esto permite consultar cambios sin colocar datos personales o texto administrativo en AstroTrace, que recibe únicamente hashes y metadatos permitidos.

La visibilidad comienza completamente desactivada. Guardar preferencias no publica un directorio, ni cambia permisos inmobiliarios.
