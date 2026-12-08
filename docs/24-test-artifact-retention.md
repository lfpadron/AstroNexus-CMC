# Conservación de artefactos de pruebas

Política preliminar propuesta en F0.2; solo inspección/dry-run autorizados. Ningún plazo autoriza una eliminación. El responsable deberá aprobar una política definitiva, custodios, ubicación, cifrado y cualquier limpieza concreta. No afecta la retención legal de documentos institucionales.

Inventario efectivo: `reports/F0.2/retention-inventory.json`. Identifica dumps, bases aisladas y volumen con tamaños, procedencia, fecha disponible, propósito y conservación. PostgreSQL no conserva una fecha de creación consultable en pg_database: cuando falta evidencia explícita se registra desconocida; una fecha de archivo no se presenta como fecha exacta de creación de la base.

| Clase | Conservación propuesta | Condición previa a futura eliminación |
|---|---|---|
| Respaldo de línea base | Conservar mientras la línea base sea referencia aceptada, con copia independiente futura | Sustituto validado, autorización específica y registro de custodia |
| Respaldo operativo | RPO/RTO y calendario aún pendientes; no hay política aprobada | Requisitos institucionales, prueba de restore y aprobación |
| Dump temporal sintético | Revisar a los 30 días, sin borrado automático | Evidencia duradera, prueba concluida y autorización por identificador |
| Base aislada restore_check_* | Revisar al cierre de la fase o a los 30 días | Dump y evidencia preservados; comprobar que no es origen ni activa |
| Evidencia protegida | Conservar indefinidamente hasta política institucional aprobada | No se limpia con cachés ni dumps; Git y hashes permiten verificarla |
| Volumen PostgreSQL del proyecto | Conservación obligatoria durante estas fases | Decisión explícita fuera de F0.2; jamás usar down -v como rutina |

Los tres dumps y bases originales son pruebas sintéticas de F0.1 protegidas en este corte, aunque no son respaldos operativos. Las dos nuevas parejas pertenecen a regresión F0.2. No se reclasifican como respaldo de producción. Se inventariaron sin leer ni reportar contenido de documentos o datos personales.

Procedimiento futuro de simulación: comparar inventario contra la lista exacta del proyecto; proponer candidatos por clase/fecha; mostrar nombre, tamaño, motivo, dependencias y evidencia retenida; revisión del responsable. La ejecución destructiva debe ser una tarea separada autorizada. No existe cron ni limpieza automática. No se ejecutaron drop database, volume rm, prune, down -v ni restauración sobre origen.

## Conservación F1.1

Se conservan los cinco dumps y cinco restore_check anteriores. Cada nuevo dump/restore y la base fuente sintética adicional figuran en `reports/F1.1/retention-inventory.json`. También se conservó bajo .cache la instalación npm bloqueada por una vista previa antigua; no se distribuye. No se ejecutaron limpiezas de volúmenes, bases, caches ni respaldos. Los intentos de comparación de esquema fallidos permanecen como evidencia, con origen intacto. La custodia/plazos requieren decisión posterior; no confundir conservación local con respaldo externo.


## Avance F1.2 — 6 de diciembre de 2026

Se conserva la evidencia anterior y cada ejecución F1.2 en una carpeta única. Ver la propuesta no aprobada en 38-retention-and-independent-custody.md; no se borraron dumps ni restauraciones.

## Implementación documental F3 — actualización autorizada

Cada ejecución F3 usa un identificador único bajo `reports/F3/runs/` y `outputs/F3/runs/`; temporales privados permanecen bajo `.cache/pytest/<run>/`. No se borran bases de pruebas al terminar (`--reuse-db` sobre nombres nuevos). Reutilizar una base puede conservar auditorías de casos transaccionales anteriores; la suite acumulativa final inicia con nombre nuevo y conserva también ejecuciones interrumpidas. No sobrescribir evidencia fallida ni fotografías anteriores. El inventario final distingue artefactos públicos sintéticos de bases, dumps, claves y archivos privados excluidos de Git.
