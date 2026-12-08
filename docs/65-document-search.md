# Búsqueda documental autorizada

La proyección PostgreSQL usa búsqueda de texto en español y un índice GIN. Metadatos tienen mayor peso que texto extraído. La normalización permite búsquedas con diferencias de acentos. No se envían archivos a proveedores externos y no se incorporan IA, embeddings ni OCR.

La autorización produce primero las versiones elegibles por institución, permisos, audiencia y estado. Solo después se calculan resultados, conteos, paginación y fragmentos. No se muestran títulos, snippets ni cantidades de versiones restringidas o fuera de ámbito. Los fragmentos son texto escapado y acotado, no HTML obtenido del documento.

La consulta tiene un máximo de 120 caracteres; la página normal contiene 20 resultados y el tamaño solicitado tiene un límite de 100. Una consulta inválida produce un error explícito. La búsqueda ordinaria no revive versiones revocadas o sustituidas; historial es una petición separada y autorizada.

La proyección es reconstruible a partir de archivos y metadatos históricos validados. `rebuild_document_search --institution UUID --actor UUID --limit 100` revisa sin modificar; `--apply --confirm` reconstruye después de revalidar facultad de custodia, bytes y escaneo. `--document-version UUID` acota una versión. El límite máximo por ejecución es 500. Cada reconstrucción aplicada se audita. No existe una tarea persistente de indexación.

Las mediciones de rendimiento deben indicar tamaño real de la base, consultas SQL, rondas, tiempos y RSS. Un índice GIN no elimina el costo de resolver audiencias. La serialización institucional y la resolución de relaciones siguen siendo riesgos de contención que requieren mediciones.
