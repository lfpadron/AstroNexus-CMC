# Registro de decisiones

| ID | Decisión | Estado |
|---|---|---|
| DEC-001 | Se admiten propietarios no médicos | Aprobado |
| DEC-002 | Se admiten personas morales propietarias | Aprobado |
| DEC-003 | Visibilidad financiera por documento | Aprobado |
| DEC-004 | Administración/comité supervisan globalmente mediante permisos específicos | Aprobado |
| DEC-005 | Cierre automático tras cinco días naturales | Aprobado |
| DEC-006 | Aprobación documental configurable por categoría | Aprobado |
| DEC-007 | Distinguir visualización de avisos, consulta, descarga y confirmación explícita por versión; versiones nuevas no heredan confirmaciones | Aprobado en mandato F0.2, 2026-12-04 |
| DEC-008 | Conservar fotografía lógica de todas las vinculaciones vigentes al leer; sin seleccionar consultorio y sin duplicar personas en totales institucionales | Aprobado en mandato F0.2, 2026-12-04 |
| DEC-009 | Una persona moral admite uno o varios representantes con cuenta personal; atribuir cada acción a la persona física | Aprobado en mandato F0.2, 2026-12-04 |
| DEC-010 | AstroNexus será maestro una vez completada, validada y autorizada la integración con control de acceso | Aprobado condicionado en mandato F0.2, 2026-12-04 |
| DEC-011 | Revocados sin sustitución fuera de vista ordinaria; histórico autorizado salvo restricción excepcional de privacidad, seguridad o legal | Aprobado en mandato F0.2, 2026-12-04 |

DEC-007–011 se ratifican como línea base funcional por autorización explícita del responsable. No se implementan en F0.2. DEC-010 no autoriza integrar ni inspeccionar/modificar el proyecto de control de acceso. Se mantienen las reservas de aceptación F0.0/F0.1 y las demás decisiones operativas pendientes.

## Decisiones técnicas adoptadas en el alcance autorizado

| ID | Decisión | Motivo/evidencia |
|---|---|---|
| ADR-001 | Monolito modular y dos superficies web | Menor complejidad, independencia pública |
| ADR-002 | UUID de identidad, sin superusuarios ni roles operativos ahora | Evitar acoplar identidad a correo o privilegio |
| ADR-003 | Auditoría con listas cerradas y trigger PostgreSQL | Cubrir ORM/bulk/SQL sin prometer custodia privilegiada |
| ADR-004 | uv/npm y proveedor Compose local en Windows | Reproducibilidad, fallo constatado del canal Docker/Podman |
| ADR-005 | Portal estático, configuración única y validación DEMO/PUBLICATION | Recursos oficiales pendientes, sin dependencias de negocio; pruebas de configuración y Playwright |

La retención de artefactos sintéticos propuesta en `24-test-artifact-retention.md` no resuelve la retención documental institucional pendiente ni autoriza eliminar datos.

Detalles pendientes adicionales: hora exacta del cierre y carrera con respuesta; estados cancelables y actores; audiencias heredadas/dinámicas; retención; aprobación por categoría concreta; responsable legal y operacional; RPO/RTO; activos oficiales. No se inventan decisiones institucionales.

## Ratificación adicional F1.1 — 2026-12-04

| ID | Decisión aprobada por el responsable |
|---|---|
| DEC-012 | Identificador visible único por torre, incluido inactivo; UUID permanente |
| DEC-013 | Excel validado, dry-run revisable, confirmación explícita, aplicación atómica y auditable |
| DEC-014 | Registros ausentes permanecen sin eliminación ni inactivación automática |
| DEC-015 | Renombrado y movimiento entre pisos explícitos y auditados por UUID; sin inferencias aproximadas |
| DEC-016 | Administración real F1.1 por comandos locales; web operativa solo con identidad/autorización definitivas F1.2 |

Se conservan DEC-001–011. No se autorizan movimientos entre torres, autenticación temporal, roles operativos, propiedad/ocupación ni sincronización externa. Las demás decisiones operativas siguen pendientes.


## Ratificación DEC-017 a DEC-024 — 2026-12-05

| ID | Decisión aprobada por el responsable |
|---|---|
| DEC-017 | Contraseña 12–20 caracteres; mayúscula ASCII, minúscula ASCII, dígito ASCII; cero a dos especiales; sin secuencias prohibidas ni componentes significativos del nombre/apellidos/correo. Argon2id, gestores/pegar, rechazo de contraseñas comunes y sin caducidad periódica arbitraria. |
| DEC-018 | TOTP obligatorio para administradores habilitados, opcional inicialmente para otros usuarios; secretos protegidos y códigos de recuperación de un solo uso. |
| DEC-019 | Sesión administrativa: 30 minutos de inactividad y 8 horas absolutas. Ordinaria: 2 horas y 24 horas. |
| DEC-020 | Invitación 72 horas; recuperación 30 minutos; tokens de un solo uso y reenvío revoca anteriores incompatibles. |
| DEC-021 | Hasta cuatro personas nombradas y tres habilitadas simultáneamente por institución; vigencia, vacaciones, suplencias, último administrador y emergencia auditada. |
| DEC-022 | Cambio de correo verifica nuevo destino, requiere reautenticación, conserva UUID y notifica al anterior; recuperación excepcional separada. |
| DEC-023 | Catálogo inmobiliario web con permisos definitivos y servicios F1.1; altas, cambios, estados, renombrados, movimientos permitidos, importación/exportación. |
| DEC-024 | Suspensión/baja revocan acceso y sesiones; identidad, relaciones y auditoría permanecen; reactivar no restituye permisos vencidos. |

Las interpretaciones técnicas de la política y de intervalos se documentan en 31; no se atribuyen al responsable decisiones adicionales. No se autoriza F1.3 ni operación productiva.

## Ratificación DEC-025 a DEC-032 — 2026-12-06

El mandato F1.3 ratifica las siguientes decisiones y autoriza su implementación local en F1.3A–E. Se conservan DEC-001–024 y todas sus reservas; las restricciones de fase anteriores se leen en su contexto histórico.

| ID | Decisión aprobada por el responsable |
|---|---|
| DEC-025 | Un consultorio admite varios propietarios y una persona puede tener varios consultorios. El porcentaje de titularidad es opcional e informativo; no determina cuotas, votos ni indivisos. |
| DEC-026 | El padrón admite propietarios sin cuenta. Personas, cuentas y relaciones se mantienen separadas; registrar o importar no crea credenciales ni activa acceso automáticamente. |
| DEC-027 | Titularidad, ocupación y representación tienen inicio, fin opcional e historial conservado. La vigencia se comprueba en cada operación protegida. |
| DEC-028 | Una persona moral admite varios representantes físicos, con facultades, ámbito y vigencia explícitos. La representación no concede automáticamente todas las facultades del propietario. |
| DEC-029 | Solo personal expresamente autorizado modifica relaciones. Propietarios y médicos consultan las propias; no existe autoasignación de titularidad, ocupación o representación. |
| DEC-030 | Excel exige validación, simulación revisable, confirmación, aplicación atómica y auditoría. No se crean invitaciones automáticamente ni se eliminan relaciones por ausencia en un archivo. |
| DEC-031 | Los nombramientos del comité tienen inicio y fin. Sus permisos derivados requieren nombramiento vigente y cesan al vencer; los permisos independientes de otros roles se conservan. |
| DEC-032 | Las preferencias de visibilidad deniegan por defecto. No se publican contactos personales automáticamente ni se crea un directorio público en esta fase. |

El control de acceso físico, QR, servicios externos, F2 y producción quedan fuera de alcance. Los límites administrativos de DEC-021 no se aplican al comité. Las interpretaciones técnicas adicionales se documentarán como ADR, sin atribuir nuevas decisiones institucionales al responsable.


## Ratificación DEC-033–047 — mandato F2

Aceptadas expresamente por el responsable. Las restricciones de fases anteriores conservan su contexto histórico; F2A–F2F está autorizada y F3 permanece fuera de alcance.

| ID | Decisión aprobada |
|---|---|
| DEC-033 | Catálogo configurable de áreas con responsables, personal, estados y vigencias. |
| DEC-034 | Ubicación: consultorio, piso, área común, torre o general. |
| DEC-035 | Prioridades baja, normal, alta y crítica; reclasificación autorizada y auditada. |
| DEC-036 | Fotografías y PDF privados con límites y validación; sin archivos reales sin escáner efectivo. |
| DEC-037 | Bitácora visible para participantes y notas internas restringidas, de solo adición. |
| DEC-038 | Respuestas a solicitudes explícitas sin editar la solicitud original. |
| DEC-039 | Cierre automático a cinco días naturales de la última resolución; idempotente. |
| DEC-040 | Solicitante cancela antes de atención; después solo administración con permiso específico y motivo. |
| DEC-041 | Vincular duplicados/relacionados sin borrar ni ampliar visibilidad. |
| DEC-042 | Autor conserva consulta histórica con cuenta/membresía vigentes; nuevo titular no hereda tickets. |
| DEC-043 | Representación con actor real, sujeto representado y facultades explícitas. |
| DEC-044 | Excel autorizado y auditado; ampliación aprobada: una fila por ciclo, Rn ilimitados y timestamps de todas las transiciones. |
| DEC-045 | Indicadores globales por administración/comité con permisos explícitos; historial inmutable. |
| DEC-046 | El portal no sustituye canales de emergencia. |
| DEC-047 | Selector inmobiliario reutilizable, accesible, con búsqueda, filtros y selección múltiple. |

## Ratificación DEC-048–062 — mandato F3

Aprobadas sin observaciones por el responsable; se conservan DEC-001–047. Operación local exclusivamente sintética. Las interpretaciones se documentan en ADR y no constituyen decisiones institucionales adicionales.

| ID | Decisión aprobada |
|---|---|
| DEC-048 | Categorías configurables con políticas independientes. |
| DEC-049 | PDF inicialmente; Excel para documentos financieros y anexos autorizados. |
| DEC-050 | Borradores editables antes de publicación, con acceso restringido. |
| DEC-051 | Aprobación configurable por categoría y separación entre publicador y aprobador cuando corresponda. |
| DEC-052 | Inicio y fin opcionales; publicación inmediata o programada. |
| DEC-053 | Periodos mes, trimestre, año o rango, independientes de publicación. |
| DEC-054 | Audiencias por institución, torre, piso, consultorio, rol y relaciones inmobiliarias. |
| DEC-055 | Lectura obligatoria configurable por documento y versión. |
| DEC-056 | Nuevos integrantes reciben documentos vigentes obligatorios que les correspondan. |
| DEC-057 | Confirmación expresa; abrir o descargar no equivale a confirmar. |
| DEC-058 | Reportes Excel por documento, versión, usuario, consultorio y fechas. |
| DEC-059 | Restricción excepcional conserva historia y auditoría. |
| DEC-060 | Servicio antimalware local compartido entre tickets y documentos. |
| DEC-061 | Búsqueda de metadatos y texto PDF autorizado; sin IA ni OCR. |
| DEC-062 | Lectura del representante atribuida a su identidad real, no automáticamente al representado. |


## Ratificación DEC-063–072 — mandato F3.1, 9 de diciembre de 2026

Aprobadas por el responsable para Preview 0.1 local, conservando DEC-001–062 y las reservas F3. No autoriza producción, datos reales, publicación externa ni F4.

| ID | Decisión aprobada |
|---|---|
| DEC-063 | Integración mediante proxy inverso local. |
| DEC-064 | Autenticación única. |
| DEC-065 | Página inicial personalizada según permisos. |
| DEC-066 | Demostración persistente. |
| DEC-067 | Datos exclusivamente sintéticos. |
| DEC-068 | Lanzadores Windows. |
| DEC-069 | Acceso opcional seguro desde dispositivos. |
| DEC-070 | Reinicialización no destructiva. |
| DEC-071 | Identificación Preview 0.1 y ambiente DEMO. |
| DEC-072 | Integración F0–F3 sin adelantar F4. |
