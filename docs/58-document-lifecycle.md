# Ciclo de vida y vigencias

El borrador nace en DRAFT. Una categoría puede exigir IN_REVIEW y APPROVED antes de publicar. Retirar de revisión o solicitar correcciones vuelve a preparación; cada edición conserva una revisión nueva e invalida la aprobación anterior. Descartar conserva el borrador. Publicar consume una revisión y sus archivos exactamente una vez.

`expected_revision` aplica control optimista. Un cambio concurrente requiere recargar; no se combinan silenciosamente decisiones de dos operadores. El bloqueo institucional serializa publicación, cambios de permisos y relaciones, confirmación, restricción y entrega final. Las pruebas de concurrencia deben mostrar sesiones PostgreSQL distintas y el orden observado, no solamente hilos Python.

La separación configurada impide autoaprobación del preparador y publicación por la misma persona que aprobó. Se comprueban nuevamente la vigencia y el ámbito del aprobador al publicar. Una política cambiada, categoría desactivada, archivo distinto, escaneo no aceptable o revisión desactualizada bloquea la publicación.

Sin inicio explícito, la vigencia comienza al publicar. El fin es exclusivo. Una versión futura no sustituye antes de su inicio a la anterior. Una versión revocada o vencida no hace reaparecer automáticamente la anterior. La vista ordinaria usa la versión vigente; el historial requiere facultad y política históricas. Una restricción prevalece sobre las consultas ordinarias, incluso históricas.

La programación conserva fecha y publicador. `publish_scheduled_documents` solo actúa mediante ejecución explícita y revalida las facultades actuales. No se instala tarea persistente. Pasar la fecha sin ejecutar el comando no publica por sí mismo. Cancelar la programación conserva el evento; editar exige salir del estado programado.

Revocar y restringir requieren motivo. No borran versión, archivo, lectura, auditoría ni respaldos, y no recuperan copias descargadas. No existe una operación ordinaria para retirar una restricción o sustituir bytes publicados.
