# Interoperabilidad del padrón

Las siete modalidades son consultorios, personas, personas morales, titularidad, representantes, ocupantes e integral. El centro está en `/portal/registry/exchange/`. Cada modalidad ofrece una plantilla vacía, simulación, exportación compatible y exportación de consulta. Para consultorios e integral se selecciona una torre autorizada.

## Procedimiento

1. Acceder con una cuenta individual autorizada, MFA y confirmación reciente cuando corresponda.
2. Elegir modalidad y «Descargar plantilla vacía». Conservar Instrucciones, encabezados y Catálogos. Las hojas de datos están vacías.
3. Capturar identificadores como texto y fechas ISO 8601 con zona horaria. Los campos obligatorios y opcionales se explican por hoja. No introducir datos clínicos, contraseñas, roles ni datos de acceso físico.
4. Elegir «Cargar y simular importación», seleccionar el archivo y confirmar. Esto crea una revisión privada, sin modificar datos de negocio.
5. Revisar errores por hoja/fila y diferencias de antes/después. Corregir el archivo completo y volver a simular si hay errores.
6. Confirmar la aplicación atómica. El recibo vence a los 30 minutos, pertenece a la cuenta e institución de origen y solo puede consumirse una vez. Un cambio de archivo, catálogo, relaciones o permisos obliga a repetir la revisión.
7. Consultar el resultado. Las invitaciones se gestionan después, individualmente, con los permisos de identidad correspondientes; importar nunca envía invitaciones.

El formato nuevo es `astronexus-registry/1`. La modalidad consultorios conserva el formato aprobado F1.1 y sus cuatro columnas. La importación integral adapta únicamente su hoja Consultorios al mismo motor F1.1; no duplica sus reglas. La huella del archivo cargado se conserva separada de esa adaptación interna.

## Referencias y dependencias

Las referencias institucionales de personas, entidades y relaciones son permanentes, de 1–40 caracteres ASCII: letras, números, punto, guion o guion bajo. Se normalizan a mayúsculas. No son correos ni nombres; no sustituyen el UUID interno. Los consultorios se identifican por torre UUID e identificador, y las especialidades por su código de catálogo.

El orden transaccional es consultorios, personas, personas morales, titularidad, representantes con facultades/selección, y ocupantes. La simulación resuelve primero todo el grafo en memoria. No se admiten referencias inexistentes o de otra institución. La validación conjunta comprueba duplicados, periodos incompatibles, porcentajes informados superiores a 100 y ocupación como propietario sin cobertura de titularidad personal.

Facultades y Consultorios representados son hojas normalizadas; Especialidades adicionales permite múltiples especialidades sin columnas rígidas. Los contactos adicionales de cuentas conservan el flujo F1.2; el intercambio del padrón cubre contacto principal. No se agregan contactos repetidos en celdas separadas por comas.

Vacío en un campo opcional conserva el valor anterior. Una fila ausente no elimina ni revoca nada. Las especialidades adicionales se agregan; su ausencia no retira las anteriores. Un porcentaje desconocido permanece vacío. La referencia de una relación no permite cambiar silenciosamente titular, persona, consultorio, periodo, porcentaje, ámbito o facultades: esas correcciones requieren el formulario individual, motivo y revisión histórica. La referencia administrativa sí puede actualizarse explícitamente en la fila existente.

## Descargas y seguridad

La exportación compatible conserva referencias y estructura importable. La consulta vigente muestra periodos actuales; la consulta histórica incluye hechos terminados/cancelados y se marca como formato de consulta no importable. No incluyen hashes de contraseñas, tokens, secretos MFA, cookies ni roles. Las celdas de texto se escriben literalmente, aun cuando comiencen con caracteres de fórmula.

Los archivos se limitan a 5 MiB, 25 MiB descomprimidos, 150 entradas ZIP, 12 hojas/columnas, 5000 filas por hoja y 12000 filas totales. Se rechazan XML inseguro, macros, vínculos externos, objetos incrustados, fórmulas, hojas/filas/columnas ocultas, celdas combinadas y caracteres de control. Estos límites no certifican ausencia de toda vulnerabilidad futura del parser.

La carga privada se cifra fuera de directorios públicos. Los planes persistidos y AstroTrace guardan metadatos, conteos y huellas, sin duplicar contenido personal de filas. Las diferencias se reconstruyen solo para la sesión autorizada. No publicar exportaciones reales en Git o evidencias; los ejemplos de F1.3 son exclusivamente sintéticos.
