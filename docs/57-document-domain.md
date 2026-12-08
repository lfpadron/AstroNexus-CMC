# Modelo de dominio documental

| Registro | Función y conservación |
|---|---|
| DocumentCategory / DocumentCategoryPolicy | Categoría configurable y revisiones inmutables de su política; desactivar no reescribe publicaciones. |
| Document | UUID y folio permanentes; categoría, modalidad, serie y periodo independientes de cada publicación. |
| DocumentDraft / DocumentDraftRevision | Estado y contador de revisión; cada edición agrega una carga normalizada y su hash. |
| DocumentFile / FileScanResult | Original cifrado, hash y tamaño exactos, validación estructural, extracción y observaciones de seguridad inmutables. |
| DocumentApproval | Aprobador, revisión y hash concretos; modificar el borrador exige una aprobación nueva. |
| DocumentVersion / DocumentVersionFile | Cadena numerada, revisión, política, publicador, fechas y archivos de un solo uso; publicación inmutable. |
| DocumentAudience / DocumentReadingRequirement | Audiencia y seguimiento propios de la versión publicada. |
| DocumentLifecycleEvent / DocumentRestriction | Transiciones y medida excepcional, conservadas con actor y motivo. |
| DocumentRecipientSnapshot | Destinatarios originales, incorporados después y personas sin cuenta al corte de publicación. |
| DocumentAccessEvent / DocumentAcknowledgement | Consulta o descarga y confirmación expresa separadas; identidad real del actor. |
| DocumentAccessOfficeSnapshot | Todas las asociaciones inmobiliarias activas aplicables al evento, con códigos y UUID históricos. |
| DocumentSearchProjection | Índice reconstruible; no es la fuente documental ni concede acceso. |

Las referencias cruzadas deben pertenecer a la misma institución. PostgreSQL controla consistencia, cadena de versiones, aprobación, correspondencia de archivos, consumo único, confirmación previa y registro de publicación. El rol de operación carece de DELETE/TRUNCATE sobre estas tablas. Solo categoría, estado del borrador, consumo del archivo y proyección tienen las actualizaciones expresamente permitidas.

Las migraciones F3 se agregan después de las históricas. Las correcciones 0004/0005 conservan sus predecesoras; no se reescribe el historial de migraciones aceptado.
