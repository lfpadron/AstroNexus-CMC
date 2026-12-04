# Registro de decisiones

| ID | Decisión | Estado |
|---|---|---|
| DEC-001 | Se admiten propietarios no médicos | Aprobado |
| DEC-002 | Se admiten personas morales propietarias | Aprobado |
| DEC-003 | Visibilidad financiera por documento | Aprobado |
| DEC-004 | Administración/comité supervisan globalmente mediante permisos específicos | Aprobado |
| DEC-005 | Cierre automático tras cinco días naturales | Aprobado |
| DEC-006 | Aprobación documental configurable por categoría | Aprobado |
| DEC-007 | Diferenciar consulta y confirmación explícita de lectura | Propuesto, pendiente ratificación |
| DEC-008 | Registrar todas las vinculaciones vigentes al momento de lectura | Propuesto, pendiente ratificación |
| DEC-009 | Una o varias personas físicas representan persona moral | Propuesto, pendiente ratificación |
| DEC-010 | AstroNexus como catálogo inmobiliario maestro futuro | Propuesto, pendiente ratificación/comparación |
| DEC-011 | Revocados sin sustitución fuera de vista ordinaria, histórico autorizado | Propuesto, pendiente ratificación |

DEC-007–011 no bloquean fundamentos. No congelar código dependiente de sus propuestas antes de ratificación. Distinción conceptual de eventos impide afirmar lecturas inexistentes, pero la política operativa final no queda resuelta por F0.

## Decisiones técnicas adoptadas en el alcance autorizado

| ID | Decisión | Motivo/evidencia |
|---|---|---|
| ADR-001 | Monolito modular y dos superficies web | Menor complejidad, independencia pública |
| ADR-002 | UUID de identidad, sin superusuarios ni roles operativos ahora | Evitar acoplar identidad a correo o privilegio |
| ADR-003 | Auditoría con listas cerradas y trigger PostgreSQL | Cubrir ORM/bulk/SQL sin prometer custodia privilegiada |
| ADR-004 | uv/npm y proveedor Compose local en Windows | Reproducibilidad, fallo constatado del canal Docker/Podman |

Detalles pendientes adicionales: hora exacta del cierre y carrera con respuesta; estados cancelables y actores; audiencias heredadas/dinámicas; retención; aprobación por categoría concreta; responsable legal y operacional; RPO/RTO; activos oficiales. No se inventan decisiones institucionales.
