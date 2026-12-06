# Administración temporal y continuidad

Nombramiento, habilitación, cuenta, membresía, rol, MFA y sesión son estados diferentes. El portal muestra por separado personas nombradas, habilitaciones programadas y administradores efectivos. No cuenta sesiones abiertas. Los avisos enumeran términos próximos en siete días, con presentación America/Mexico_City; los timestamps persistidos son UTC.

Cada institución admite hasta cuatro personas distintas nombradas y tres habilitadas simultáneamente. Los intervalos incluyen inicio y excluyen término; término nulo es abierto. Los controles PostgreSQL evalúan el instante actual y todos los puntos de cambio futuros, incluidas membresías, roles, nombramientos y periodos. Rechazan solapamientos propios, ámbito incorrecto, duración inválida y habilitación fuera del nombramiento.

La protección de continuidad se activa al completar el primer administrador efectivo y no se puede desactivar. Las modificaciones posteriores deben conservar al menos uno válido en cada tramo. Las comprobaciones diferidas permiten programar vacaciones, suplencia y regreso en una sola transacción sin aceptar huecos al commit. El calendario accesible es una tabla cronológica por inicio y término; no requiere arrastrar elementos ni interpretar colores.

La persona no puede ampliar unilateralmente su nombramiento, habilitación o roles. No se editan inicios históricos ni se terminan retroactivamente periodos. Cancelar un periodo futuro conserva el registro inactivo; terminar uno vigente conserva el tramo ocurrido. Durante vacaciones los roles ordinarios propios siguen disponibles según sus permisos. La pérdida de MFA, cuenta o rol también entra en la evaluación de cobertura.

El bootstrap es un comando técnico local, confirmado, para una institución sin nombramientos. Emite una invitación sintética sin contraseña inicial. --resend únicamente reenvía el primer bootstrap aún pendiente, sin ampliar vigencias. No se usa como atajo para administrar una institución ya operativa.

La recuperación de emergencia es otro comando, separado del portal y reservado al rol PostgreSQL de migración. Exige usuario sintético existente, membresía, rol, nombramiento y periodo vigentes, motivo y confirmación. Registra correlación y motivo en un historial de solo adición, revoca sesiones/códigos previos y emite recuperación de contraseña más un código excepcional de 30 minutos. Exige MFA nuevo. No crea una quinta persona nombrada, una cuarta habilitada ni prolonga periodos vencidos. La cuenta de operación carece de acceso a su registro técnico.

La emergencia se probó únicamente en bases de prueba. Recuperación institucional real ante ausencia total de administradores válidos requiere un procedimiento institucional y autorización posteriores; no se conservan privilegios expirados para resolverla.
