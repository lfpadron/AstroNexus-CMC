# Autorización funcional de tickets

Toda petición requiere cuenta y membresía activas, sesión válida, rol vigente, permiso explícito y ámbito. Se mantienen MFA, reautenticación y revocación de F1.2. Un UUID, correo, propiedad de consultorio o captura histórica de autorización no es una credencial.

| Perfil | Acceso por defecto |
|---|---|
| Médico o propietario | Crear y consultar tickets propios; aportar información, responder, rebotar, aceptar o cancelar cuando el estado lo permite |
| Personal de servicio | Acceso propio más bandeja de sus áreas con asignación vigente; toma, avances, notas internas y solicitudes de información |
| Responsable de área | Personal más asignación, reclasificación, resolución, supervisión y exportación dentro de su ámbito |
| Coordinación de tickets | Consulta institucional, asignación, transferencias, reclasificación, cancelación autorizada, relaciones, áreas, mandatos y restricción de evidencia |
| Supervisión de tickets | Consulta, indicadores y exportación del ámbito autorizado |
| Comité | Supervisión únicamente con nombramiento institucional vigente, además de sus permisos propios |
| Administración técnica o publicador | Ningún permiso de tickets por ese rol aislado |

Resolver, ver notas internas y exportarlas son permisos diferentes. La coordinación y supervisión no reciben notas internas por defecto. `ticket.export_internal` no se entrega a ningún rol inicial; su concesión exige una decisión administrativa explícita, además de autorización sobre cada ticket incluido.

La visibilidad propia usa la participación del solicitante o creador, no la titularidad actual del inmueble. Un nuevo propietario u ocupante no hereda tickets anteriores. El creador conserva consulta histórica; operar en representación vuelve a exigir la facultad vigente correspondiente. Un permiso revocado bloquea futuras operaciones y descargas.

Las personas morales requieren representación vigente, titularidad actual del consultorio, ámbito de consultorios y una de cinco facultades expresas: crear, responder, rebotar, aceptar y cancelar. Las representaciones de F1.3 no obtienen facultades de tickets automáticamente. Los mandatos personales permiten representar a una persona sin cuenta, con delegado, persona, consultorio opcional, vigencia, facultades y motivo. No conceden acceso general al padrón.

La matriz ejecutada se entrega en `reports/F2/permission-matrix.json`. Las pruebas de revocación compiten con operaciones reales en PostgreSQL en ambos órdenes; una operación ya comprometida conserva su historial, y una que adquiere el bloqueo después de la revocación se deniega.
