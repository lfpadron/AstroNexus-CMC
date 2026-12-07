# Seguridad y privacidad del padrón

La autorización requiere sesión válida, cuenta y membresía vigentes, permiso funcional, ámbito y relaciones actuales. Ni el UUID, la presencia de un enlace, el rol de propietario, la clasificación profesional ni administrar cuentas conceden acceso al padrón por sí mismos. Los roles/permisos existentes se conservan y las concesiones nuevas son explícitas.

## Límites de confianza

| Entrada o frontera | Control |
|---|---|
| UUID de URL o formulario | Consulta institucional y autorización en servidor; la sesión fija actor e institución |
| Cuenta y persona | Vinculación explícita única; sin inferencia por contacto; concurrencia serializada |
| Titularidad | Exactamente una FK personal o moral, periodos válidos y porcentajes coherentes |
| Representación | Facultades cerradas, ámbito explícito e intersección con titularidad moral vigente |
| Ocupación | Periodo independiente; OWNER_OCCUPANT requiere titularidad personal de todo el intervalo |
| Comité | Rol más nombramiento vigente; otros roles se evalúan independientemente; sin autoadjudicación |
| Excel | Parseo acotado, contexto y plan inmutables, cifrado, TTL y aplicación transaccional |
| API propia | Sesión, permiso definitivo, método de lectura y rechazo de parámetros para suplantar ámbito |
| Auditoría | Solo adición, contexto sujeto/actor/institución y metadatos de catálogo cerrado |
| Historial de relaciones | Revisiones privadas de solo adición; FK del sujeto y actor institucional |

La lectura propia revela consultorio, disponibilidad y razones de acceso del solicitante. No revela contactos de otros titulares, ocupantes o representantes. El padrón administrativo exige permisos separados por dominio. Mis consultorios muestra estados vacíos sin sugerir que el usuario deba autoadjudicarse relaciones.

## Amenazas y alcance residual

Revocar una representación, terminar una ocupación, retirar un permiso o vencer un nombramiento debe producir efecto en la siguiente operación protegida, incluida la confirmación de un lote. Si existe otro origen vigente, se conserva ese acceso independiente. Las pruebas de carrera utilizan sesiones PostgreSQL distintas; una prueba unitaria secuencial no se describe como concurrencia.

Los operadores con privilegios de propietario/superusuario podrían cambiar controles. Los guards y grants protegen frente al rol ordinario y errores de aplicación; no se afirma inviolabilidad. La restauración verifica datos y esquema en una base separada; las claves MFA se custodian aparte del dump. La custodia externa continúa pendiente.

Las seis preferencias propias de directorio comienzan desactivadas. No publican un directorio ni habilitan búsqueda general de personas. Nombre profesional, contacto profesional, descripción, especialidades y consultorios son opciones independientes. Contactos personales adicionales no se publican automáticamente.

Se conserva OBS-026: los formularios privados necesitan JavaScript para enviar POST al mismo origen con CSRF y `no-referrer`. No se permiten orígenes nulos ni excepciones globales a CSRF. Sin JavaScript, la interfaz explica la dependencia. Se requiere revisión humana de comprensión y accesibilidad específica de F1.3.

Continúan pendientes escaneo OCI efectivo, Docker y Ubuntu independientes, HTTPS/correo reales, política institucional de privacidad, recuperación administrativa institucional, controles de despliegue y pruebas de capacidad. No se autoriza operación real ni exposición del portal privado de desarrollo fuera de loopback.
