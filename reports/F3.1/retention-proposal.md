# Retención F3.1 — propuesta sin eliminación

Conservar todos los reportes, resultados, outputs, migraciones, tags y commits históricos. Conservar las bases original, F2, F3, Preview original/restaurada/reset y las bases de pruebas, incluso los intentos fallidos. Conservar cada volumen, respaldo, clave y snapshot privado. Esta entrega no autoriza borrar nada.

El [inventario](retention-inventory.json) registra la referencia activa, destinos y tamaños de Preview; el [inventario histórico privado](historical-private-inventory.json) y la [inspección inicial](initial-inspection.json) conservan los elementos anteriores. El [control de integridad](integrity-check.json) compara hashes y fuentes PostgreSQL. Las llaves se enumeran por ruta y hash, nunca por contenido.

Una eventual depuración requiere autorización específica del responsable, inventario actualizado, identificación de la instancia que se seguirá usando, prueba de restauración y custodia independiente de las claves. Primero podrían evaluarse cachés de compilación y artefactos reproducibles; no asumir que una base de pruebas o un intento fallido es prescindible. El inventario es evidencia temporal, no una política automática de vencimiento.

| Clase | Dependencias | Criticidad / regeneración | Tamaño y antigüedad |
|---|---|---|---|
| Baselines y evidencias históricas | Commits, tags, referencias cruzadas | Alta; evidencia ejecutada irrepetible como hecho histórico | Manifiestos inicial y de integridad; conservar sin vencimiento automático |
| Base original | Roles, migraciones y auditoría | Alta; no reemplazar por una demo ni restaurar encima | `database_sizes`; comparación de tablas inicial/final |
| Demos aceptadas F2/F3 | Base, llave y archivos asociados | Alta; no regenerar con fixtures nuevos | Inventario histórico, referencias de aceptación |
| Demos de trabajo Preview | UUID, referencia, volumen Linux, llave, metadatos y archivos | Alta mientras exista trabajo; inicio no regenera estado | `preview_files` registra bytes y fecha UTC; `database_sizes` registra base |
| Bases de pruebas | Versión de código, comando, reporte y fixtures | Media; repetibles como pruebas, sin sustituir la evidencia anterior | Nombres `test_*` y tamaños; conservar hasta política aprobada |
| Restauraciones | Paquete de origen y clave separada | Alta; prueban recuperación y pueden contener trabajo posterior | Bases `restore_check_*` e instancias con `restored_from` |
| Respaldos | Dump, esquema, archivos, manifiesto y llave | Alta; el estado histórico exacto no se reconstruye desde una base cambiante | Bytes, hash y fecha de manifiesto; no vencer por antigüedad sola |
| Archivos privados y claves | Asociación exacta con su base/instancia | Alta; clave perdida no se regenera para descifrar lo anterior | Inventario histórico y Preview; jamás contenido en reportes |
| Artefactos regenerables | Lockfiles, código, digest OCI y herramientas locales | Media; builds/cachés pueden reconstruirse solo con dependencias disponibles | Directorios de build fechados y tamaños en inventario |
| Dependencia no determinada | Revisión del operador antes de clasificar | Alta por precaución; no asumir regenerabilidad | Mantener inventario y resolver origen antes de proponer borrado |

Los volúmenes Linux contienen el estado operativo mientras la demo está activa. Las copias de Windows se actualizan mediante snapshots verificados al detener o respaldar. No intercambiar ni borrar llaves o volúmenes. Una copia y su clave en la misma laptop no acreditan custodia independiente.
