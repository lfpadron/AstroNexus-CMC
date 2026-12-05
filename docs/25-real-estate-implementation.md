# Catálogo inmobiliario F1.1

F1.1A+B+C+D implementa `apps.real_estate` en el monolito Django. No se inicia F1.2. La administración real se limita a comandos locales, DEC-016; no hay autenticación provisional ni administración web del negocio.

| Entidad | Padre | Identidad de negocio |
|---|---|---|
| Institution | Ninguno | code único global |
| Campus | Institution | code único dentro de la institución |
| Building | Campus | code único dentro de la sede |
| Floor | Building | code único dentro del edificio; sort_order explícito |
| Office | Building y Floor | identifier único dentro del edificio, incluso inactivo |

Todas conservan UUID, estado individual y timestamps UTC. Los códigos admiten texto, números como texto, guiones y acentos; no se restringen al patrón N908. Se recortan espacios ASCII exteriores y se convierte a mayúsculas con la misma función PostgreSQL usada por el trigger. Los límites son 32 caracteres para códigos, 120 para nombres, 300 para domicilio y 500 para descripción opcional. Se rechazan controles Unicode Cc/Cf. Los pisos tienen orden entre −1000 y 1000.

PostgreSQL aplica índices únicos por expresión `lower(trim(...))`, FK, una FK compuesta `Office(floor_id, building_id) → Floor(id, building_id)` y triggers de identidad permanente. Un cambio directo del padre de sede, edificio o piso, o del edificio de un consultorio, se rechaza. `move_office` cambia únicamente el piso dentro del edificio. `rename_office` cambia el identificador sin cambiar UUID. No se infieren movimientos o renombrados a partir de Excel.

El estado efectivo es la conjunción del estado individual y de todos los ancestros. No se materializa ni propaga a hijos: reactivar un edificio no reactiva los consultorios inactivados individualmente. Las consultas de consultorios usan joins, filtros y orden estable; la jerarquía completa emplea cinco consultas con prefetch. Los resúmenes distinguen activos individuales, inactivos y activos no disponibles por un ancestro.

El bootstrap explícito crea CMC / Revolución 1225 / CMC y PB, 1…11. Los códigos técnicos son `CMC`, `REV1225`, `CMC`. La repetición conserva UUID, nombres modificados y estados existentes y reporta discrepancias; no crea consultorios oficiales. No corre al arrancar ni desde migraciones. El catálogo operativo queda separado de `institution.json`, que controla el portal público estático. Una eventual correspondencia con esa configuración parte del código técnico CMC y requiere revisión institucional; no hay sincronización automática.

Los servicios transaccionales son `create_entity`, `update_entity`, `set_status`, `rename_office`, `move_office`, `bootstrap`, `dry_run` y `apply_import`. Las actualizaciones generales admiten nombre, domicilio, descripción u orden según la entidad. Identidad, parentesco y estado requieren operaciones específicas. Ningún servicio elimina registros.

La protección ordinaria combina `PROTECT`, restricciones y privilegios mínimos. El rol operativo tiene SELECT/INSERT/UPDATE en catálogo y SELECT/INSERT en auditoría; no DELETE/TRUNCATE/DDL. No se promete inviolabilidad frente al propietario o superusuario de PostgreSQL.
