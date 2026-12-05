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
