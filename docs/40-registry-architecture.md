# Padrón y relaciones inmobiliarias F1.3

Producto de Astrogato Labs. Este módulo no es un expediente clínico ni un sistema de control de acceso físico.

El módulo `real_estate_relationships` agrega inscripciones personales, personas morales, titularidades, representación, ocupación, nombramientos de comité y preferencias privadas. Reutiliza identidad, perfiles y especialidades F1.2, el catálogo UUID F1.1 y AstroTrace. Las decisiones de modelo y vigencia se desarrollan en ADR-013 y ADR-014.

| Concepto | Autoridad y conservación |
|---|---|
| PersonRecord | Inscripción institucional y referencia estable; comparte PersonProfile, con cuenta opcional |
| LegalEntity | Persona moral propietaria; distinta de Company como empleador de servicios |
| OfficeOwnership | Un titular físico o moral por periodo; copropiedad mediante varias filas |
| LegalRepresentation | Persona física, persona moral, facultades explícitas y ámbito temporal |
| OfficeAssignment | Ocupación muchos a muchos, independiente de rol o profesión |
| CommitteeAppointment | Nombramiento que condiciona permisos de COMMITTEE_MEMBER |
| DirectoryVisibilityPreference | Seis preferencias propias desactivadas por defecto; no publica contenido |
| RegistryImportReview | Recibo privado vinculado a usuario, institución, archivo y caducidad |
| RelationshipRevision | Valores anteriores/posteriores y motivo de correcciones, en historial privado de solo adición |

Los cambios pasan por servicios transaccionales y autorización en servidor. La base rechaza referencias entre instituciones, reasignaciones de identidad y borrado ordinario; los guards preservan controles anteriores. Los privilegios de ejecución no incluyen DELETE ni TRUNCATE sobre padrón, y AstroTrace mantiene su protección de solo adición. Esto no promete resistencia frente a operadores privilegiados.

La consulta propia devuelve los orígenes válidos de cada consultorio sin duplicarlo. Se evalúan sesión, cuenta, membresía, permiso, vigencia, persona activa, titularidad y facultades representativas en la solicitud actual. El catálogo inactivo se presenta como no disponible. Ninguna relación permite acceso físico, gestión de otro módulo o autoasignación.

## Evolución de pruebas anteriores por DEC-031

`authorize_catalog_request` en `tests/identity_helpers.py`, `test_RBAC_self_assignment_revocation_and_membership_are_immediate` y `test_API_final_scope_ordinary_denial_and_invalid_filters` conservan nombres y todas sus aserciones. Sus preparaciones agregan un nombramiento vigente al comité. `tests/identity_demo.py` hace lo mismo en cada demostración nueva; las demostraciones y evidencias anteriores no se modifican. Los casos nuevos prueban rol sin nombramiento, expiración y conservación de permisos independientes.

`test_WEB_admin_invitation_role_profile_and_lifecycle_mutations` también conserva sus aserciones históricas: agrega primero la comprobación de denegación con rol de comité sin nombramiento, crea el nombramiento explícito y comprueba después el acceso y las revocaciones anteriores. DEC-031 justifica esta evolución; no se reemplazó por un permiso más amplio.

## Conexiones del entorno local

Durante la preparación F1.3 se observaron 97 conexiones `idle` del backend de desarrollo y agotamiento de los slots ordinarios de PostgreSQL. Se detuvo solo ese servicio y se configuró `CONN_MAX_AGE=0` en development para cerrar conexiones al terminar cada solicitud, incluido el sondeo de disponibilidad. Las pruebas y la configuración de producción conservan su configuración independiente. La corrección requiere reconstruir la imagen local antes de verificar Compose; no constituye despliegue productivo.

La validación descubrió que el proveedor local conservaba el contenedor antiguo al ejecutar `up --no-build`, aun con la etiqueta de imagen reconstruida. Se compararon los IDs de imagen y la configuración efectiva, se recreó únicamente backend con `--force-recreate --no-deps` y se verificaron 50 consultas de disponibilidad: cero conexiones ordinarias remanentes. No se recrearon volúmenes ni PostgreSQL.

El campo de formulario `action` del intercambio también reveló una colisión con la propiedad DOM `form.action`. El transporte privado ahora lee el atributo mediante `getAttribute('action')`. Conserva validación de origen, CSRF, `credentials: same-origin` y `no-referrer`; las descargas reales por navegador validan el cambio.
