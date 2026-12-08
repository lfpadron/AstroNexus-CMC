# Cuarentena, almacenamiento y extracción

Los originales documentales se conservan cifrados fuera de static/media públicos, bajo el directorio privado de la demostración o instalación. La ruta se deriva de UUID, nunca de un nombre proporcionado por el usuario. Se rechazan rutas y enlaces simbólicos. El nombre visible no identifica la ruta física. Descargar exige sesión, autorización actual, versión y archivo relacionados, comprobación de hash/tamaño y escaneo aceptable.

Los bytes originales aceptados se entregan sin una sustitución silenciosa. La validación PDF puede procesar una representación interna para detectar estructuras inseguras, pero no reemplaza el original documental. El archivo derivado de tickets conserva su propio hash y observación de escaneo. Los documentos publicados, rechazados y huérfanos no se eliminan automáticamente.

Límites actuales: 25 MiB por archivo, hasta cinco por revisión y 100 MiB por revisión, con un máximo menor configurable por categoría. Un archivo temporal no publicado vence para su selección después de 30 minutos; no se borra al vencer. Un archivo seleccionado pertenece a un borrador y se consume una vez al publicar. Reconstruir o reescanear no permite reutilizarlo en otra publicación.

El parser se ejecuta en un proceso con plazo y RSS acotados. PDF rechaza cifrado, contenido activo, adjuntos y estructuras no admitidas; tiene límites de páginas, objetos y profundidad. La extracción de texto está limitada y no ejecuta OCR. Un PDF de imagen puede ser válido y conservar estado NO_TEXT. El producto no certifica accesibilidad del PDF por haberlo aceptado.

XLSX se inspecciona como archivo ZIP/XML antes de abrirlo. Se rechazan macros, objetos incrustados, relaciones externas, enlaces y fórmulas no admitidas. Hay límites de entradas, expansión, partes, nodos, filas y columnas. Las fórmulas financieras ordinarias permitidas no se ejecutan en el servidor. Se conserva el original exacto, con su hash.

`reconcile_document_storage` realiza un inventario de solo lectura de ausentes, corruptos, rechazados, no consumidos y huérfanos. No repara ni borra. Fallos de disco, pérdida de claves o discrepancias bloquean la operación afectada y deben investigarse conservando evidencia. La política de retención y custodia externa requiere aprobación institucional.
