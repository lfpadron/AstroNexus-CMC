# Contrato inmobiliario para integración futura

`contracts/real-estate-v1.schema.json` es JSON Schema Draft 2020-12 del consultorio aplanado. `real-estate-v1.example.json` es ficticio y se valida con comprobación de UUID y fechas, junto con una salida real del serializador sobre PostgreSQL de pruebas.

El contrato expone UUID y códigos de institución, sede, edificio y piso; UUID e identificador del consultorio; orden de piso; descripción; estados individual/efectivo; y `updated_at` UTC terminado en Z. `id` y `office_id` representan el mismo UUID permanente. Las vistas de entidades superiores exponen los identificadores de sus ancestros y sus propios campos de nombre/código, sin fingir que son consultorios.

Rutas preparadas: `/api/v1/real-estate/institutions/`, `campuses/`, `buildings/`, `floors/`, `offices/`, con detalle por UUID. Los querysets proporcionan filtros jerárquicos, estado, búsqueda de consultorio y orden estable. Paginación de 25, máximo 100 por página. Los endpoints usan `DenyAll` explícito, incluso para usuarios autenticados y con DEBUG; no hay writes, tokens de desarrollo ni banderas que autoricen el catálogo. Serializadores, filtros y paginación se prueban directamente sin exponer una excepción en tiempo de ejecución.

Para integrar otro sistema en una fase autorizada, mantener una tabla de correspondencia externa por sistema, entidad y UUID local, con identificador externo como dato separado. Confirmar origen, ámbito institucional, cardinalidad, responsables y conflictos antes de crearla. Nunca reutilizar correo, identificador visible o código como UUID. Los renombrados no rompen la correspondencia y las inactivaciones no borran historial.

No se ha inspeccionado ni modificado el proyecto externo de control de acceso. No hay sincronización, claves externas reales, llamadas de red de aplicación ni despliegue. DEC-010 continúa condicionada y DEC-016 reserva la administración web para F1.2 con autorización específica.
