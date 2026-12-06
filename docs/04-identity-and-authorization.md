# Identidad y autorización

**Aprobado para F1.2:** alta solo por invitación al correo principal, un uso y 72 horas; primera contraseña establecida por destinatario. UUID permanente separado del correo. Nombre, apellidos, correo y teléfono principales obligatorios. Hasta cuatro contactos adicionales como registros independientes, cada uno con tipo y distinción entre informativo y autorizado para notificaciones.

Médicos: especialidad principal, adicionales opcionales y uno o varios consultorios. Propietario no médico: sin especialidad obligatoria. Administrativo: empresa y una o varias áreas, sin exigir especialidad ni consultorio. Múltiples roles/perfiles en una cuenta. Preparar asistentes/recepcionistas.

## Matriz inicial de permisos (futura)

`Propio` exige identidad; `área` exige asignación vigente; `audiencia` exige autorización del documento; `explícito` no se deduce del cargo. Ausencia de concesión implica denegación.

| Rol/condición | Crear ticket | Consultar/atender | Supervisar globalmente | Publicar | Leer documentos/finanzas | Administrar cuentas |
|---|---|---|---|---|---|---|
| Médico | Sí activo | Propio | No | No | Audiencia | No |
| Propietario | Sí activo | Propio | No | No | Audiencia | No |
| Personal de servicio | Sí activo | Área autorizada | No | No | Audiencia | No |
| Responsable de área | Sí activo | Área; resolver | No | No | Audiencia | No |
| Publicador | Sí activo | Propio | No | Alcance explícito | Audiencia | No |
| Integrante comité | Sí activo | Propio | Permiso explícito | Si además publicador | Audiencia | No |
| Administración | Sí activo | Propio/área | Permiso explícito | Si además publicador | Audiencia | No |
| Administrador sistemas | Sí activo | Propio | No por su cargo | No por su cargo | Audiencia, sin bypass | Sí, alcance institucional |

`Administración` es una condición organizacional; su composición en roles de personal/responsable requiere definición. La supervisión no equivale automáticamente a ejecutar toda transición. La cancelación requiere permiso específico y motivo; matriz final por estado pendiente.

Máximo tres administradores activos por institución: futuro bloqueo transaccional sobre institución y prueba concurrente, incluyendo reactivación y transferencias. MFA obligatorio antes de operación real. Preparar recuperación, revocación de sesiones, rotación de tokens y procedimiento de emergencia con doble control, registro y posterior revisión. No habilitar cuentas administrativas por CLI en F0.1 (`create_superuser` rechaza explícitamente).

**Implementado:** modelo personalizado desde primera migración, hash de contraseña Django, normalización de correo y unicidad sin distinguir mayúsculas; REST deniega incluso autenticados salvo política explícita. No hay endpoints de registro/login/roles ni panel admin. Invitaciones futuras almacenarán hash del token, expiración UTC, consumo atómico, respuestas sin enumeración y límites de intentos. La limitación de tres administradores y MFA no pueden probarse todavía.


## Alcance autorizado F1.2

DEC-017–024 sustituyen las previsiones de implementación futura para identidad: se conserva User y su UUID; membresías, roles y permisos se evalúan por institución y vigencia. El límite de tres corresponde a habilitaciones simultáneas, no a cuentas ni al máximo de cuatro nombramientos. No hay autorización ordinaria por is_staff/is_superuser. Detalles de implementación y matriz se publicarán con la evidencia F1.2; esta ratificación por sí sola no valida controles.


## Avance F1.2 — 6 de diciembre de 2026

La identidad, autorización por sesión y ámbitos F1.2 están implementadas. Véanse 32-identity-architecture.md y la matriz reports/F1.2/permission-matrix.json. Las descripciones de fases anteriores conservan su contexto histórico.
