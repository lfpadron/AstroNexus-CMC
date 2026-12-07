# Evidencias privadas

Se admiten JPEG, PNG, WebP y PDF; hasta cinco archivos por operación, diez MiB por archivo y cien MiB acumulados por ticket de forma predeterminada. El límite acumulado institucional es configurable. Se contabilizan los originales retenidos, incluidos temporales. No hay endpoint público ni rutas estáticas de evidencias.

La extensión y el MIME declarado deben corresponder al contenido detectado. Las imágenes se decodifican, verifican y reconstruyen sin metadatos EXIF; no se admiten animaciones, tamaños excesivos ni contenido concatenado. Los PDF tienen límites de páginas/objetos/profundidad y rechazan cifrado, formularios, JavaScript, acciones, enlaces externos y archivos incrustados. La reconstrucción del PDF no equivale a un análisis antimalware.

**No hay motor antimalware efectivo integrado.** La operación ordinaria falla cerrada. Solo bases sintéticas `f2_demo_*` o `test_f2_*`, con activación explícita y una lista exacta de SHA-256 controlada por el servidor, pueden aceptar archivos sintéticos. Esos registros se marcan `SYNTHETIC_ONLY`. Ningún resultado de parser autoriza archivos reales para producción.

Original y copia saneada se cifran por separado con la clave privada de identidad y nombres UUID confinados bajo `IDENTITY_PRIVATE_ROOT/ticket-evidence`. La base conserva hashes y tamaños de ambas variantes, actor, ticket, ciclo, visibilidad y validación. La descarga entrega únicamente la copia saneada como adjunto, con `no-store`, CSP sandbox y autorización vigente.

## Consistencia

1. Se valida y escribe el par cifrado antes de insertar el temporal en PostgreSQL.
2. El temporal queda vinculado a actor, ticket, ciclo y visibilidad durante treinta minutos.
3. Publicar vuelve a comprobar ambos archivos y consume el temporal una sola vez, dentro de la misma transacción que la bitácora, asociación y auditoría.
4. No se mueve un archivo después del commit. Un fallo de respuesta conserva una publicación válida y un reintento no duplica el registro.

Una escritura parcial o rollback puede dejar archivos huérfanos inaccesibles. `reconcile_ticket_evidence --dry-run` detecta faltantes, corrupción, temporales y huérfanos sin borrarlos. Restringir una evidencia agrega actor/fecha/motivo y bloquea futuras descargas, conservando bytes e historial. Una política de eliminación y custodia externa queda pendiente de aprobación.
