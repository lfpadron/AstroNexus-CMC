# ADR-025 — Escaneo de bytes exactos y retención privada

Estado: interpretación F3 de DEC-049 y DEC-060.

`file_security` registra observaciones inmutables identificadas por operación, hash, tamaño, motor y firmas. Documentos conserva original validado; tickets conserva escaneo de original y derivado. Cambiar bytes invalida la observación correspondiente. La última observación prevalece, incluso si es un fallo; no se busca una anterior favorable.

Publicar exige generación aceptable actual y comprobación final de bytes. Descargar una publicación conserva evidencia del escaneo histórico y comprueba disponibilidad y actualidad del motor; una actualización posterior de firmas no reescribe el hecho histórico. Un reescaneo explícito agrega una observación. No se programa reescaneo masivo del pasado.

Una excepción sintética exige base de pruebas/demostración, bandera y lista exacta de hashes; no autoriza un archivo diferente ni ignora una detección. Se identifica como SYNTHETIC_ONLY y no se usa para cerrar la validación del motor real.

Los archivos rechazados, temporales vencidos y huérfanos quedan cifrados y retenidos. La conciliación solo inventaría. No se implementa limpieza hasta contar con política institucional y autorización. ClamAV local sin margen suficiente permanece bloqueado; no se debilitan límites del host para probarlo.
