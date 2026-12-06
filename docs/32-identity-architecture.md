# Identidad institucional F1.2

Se conserva el modelo User existente y su UUID. El correo principal normalizado es una credencial modificable y única; ni el correo, ni un rol, ni una relación inmobiliaria sustituyen el identificador permanente. No se importaron personas reales ni se modificaron los 17 consultorios incorporados por el responsable.

PersonProfile conserva nombre, apellidos y teléfono principal. ContactMethod admite hasta cuatro contactos adicionales activos, informativos y sin capacidad de autenticar o recuperar cuentas. Autorizar notificaciones exige verificación; F1.2 no implementa entrega real. ProfessionalProfile pertenece a una membresía: médico requiere especialidad principal para completar su perfil; propietario no médico no la necesita. Las especialidades adicionales conservan historia mediante inactivación.

InstitutionMembership relaciona persona e institución con intervalo [inicio, término). RoleAssignment agrega rol, ámbito y vigencia. Company identifica empleador/prestador; ServiceArea identifica áreas de trabajo; StaffAssignment registra personal y responsables. Nada de esto acredita titularidad, ocupación, representación legal ni acceso físico. Esas relaciones siguen fuera del alcance.

La autorización central está en `identity/authorization.py`. Cada operación consulta sesión, versión de credenciales, cuenta, institución, membresía, permiso, ámbito y vigencias. Los servicios sensibles repiten la comprobación dentro de la transacción, después de tomar bloqueos ordenados por institución y usuario. La API usa esos mismos permisos y el catálogo web delega en las primitivas F1.1.

Los permisos son explícitos, definidos en `identity/policy.py` y materializados en tablas. No existe superusuario universal ni concesión implícita por administrar cuentas. SYSTEM_ADMIN recibe exclusivamente los permisos actuales enumerados; su ejercicio administrativo requiere también nombramiento, periodo habilitado y MFA. Los roles ordinarios se acumulan por institución. La matriz efectiva y su evidencia se publican en `reports/F1.2/permission-matrix.json`; cambiar una concesión requiere una operación autorizada, no reiniciar la aplicación.

Los periodos, límites, ámbitos, credenciales inmutables e historial tienen controles PostgreSQL adicionales. La base no implementa por sí sola toda la autorización por sesión: el rol técnico de operación es compartido por el servidor. Un operador privilegiado puede eludir controles de aplicación y alterar infraestructura; no se afirma inviolabilidad.

Se añadieron migraciones nuevas de core, identity y audit. Se preservan las migraciones anteriores inventariadas. No se sustituyó PostgreSQL por SQLite ni se introdujeron servicios de fases futuras.
