# Modelo conceptual

Solo `User` y `AuditEvent` tienen migraciones en F0.1. El diagrama restante define contratos de evolución, no tablas existentes.

```mermaid
erDiagram
  Institution ||--o{ Campus : contains
  Campus ||--o{ Building : contains
  Building ||--o{ Floor : contains
  Floor ||--o{ Office : contains
  User ||--o{ InstitutionMembership : belongs
  Institution ||--o{ InstitutionMembership : scopes
  User ||--o{ Contact : owns
  User ||--o{ OfficeAssignment : occupies
  Office ||--o{ OfficeAssignment : receives
  Office ||--o{ OfficeOwnership : owned
  User o|--o{ OfficeOwnership : individual_owner
  LegalEntity o|--o{ OfficeOwnership : corporate_owner
  LegalEntity ||--o{ LegalEntityRepresentation : represented
  User ||--o{ LegalEntityRepresentation : representative
  Institution ||--o{ Ticket : scopes
  User ||--o{ Ticket : requests
  Ticket ||--o{ TicketEvent : records
  Document ||--|{ DocumentVersion : versions
  DocumentVersion ||--o{ ReadingEvent : records
  User ||--o{ ReadingEvent : performs
  DocumentVersion ||--o{ CalendarEvent : originates
```

Las relaciones temporales usarán `valid_from` incluido y `valid_to` excluido; `NULL` significa vigente sin fin definido. No borrar historial al cerrar relaciones. `OfficeOwnership` requiere exactamente uno entre propietario físico/jurídico. DEC-009 ratificada: una persona moral puede tener varios representantes; cada representante utiliza cuenta personal y las acciones se atribuyen a esa persona física.

DEC-007/008 ratificadas: `ReadingEvent` distingue visualización de aviso, consulta, descarga y confirmación por versión; `ReadingContext` futuro conserva fotografía lógica de todas las vinculaciones vigentes. No seleccionar consultorio para consultar un documento institucional ni duplicar personas en estadísticas. No se crean tablas en F0.2.

Entidades de negocio con UUID, timestamps UTC y pertenencia institucional explícita. Folios y nombres visibles son mutables y no son claves de integración. `User.email` único sin distinguir mayúsculas; el UUID permanece al cambiarlo. Nombre, apellidos, teléfono y perfiles se incorporarán en F1.2 con reglas de completitud antes de activar cuentas operativas.

Actor y entidad en auditoría son referencias UUID históricas, sin borrado en cascada. No existe FK institucional todavía porque el catálogo se implementará en F1.1; deberá validarse en los servicios al existir.

## Autorización F1.1

Se autoriza implementar únicamente la jerarquía inmobiliaria. Office referencia torre y piso con consistencia PostgreSQL, identificador único por torre incluso inactivo y UUID permanente. Disponibilidad efectiva derivada de estados propios/ascendientes sin sobrescribir descendientes. Propiedad, representación, ocupación y membresía siguen futuras. Nuevos eventos inmobiliarios requieren institución existente, conservando intactas referencias opcionales/sintéticas históricas.


## Evolución autorizada F2

F2 separa ServiceTicket permanente, TicketCycle, TicketTransition, TicketAssignment, TicketEntry y TicketAttachment. El folio de tickets es inmutable, a diferencia de identificadores visibles del catálogo. Los modelos F1.2/F1.3 implementados sustituyen las referencias futuras anteriores sin reescribirlas.

## Implementación documental F3 — actualización autorizada

Documento y versión tienen UUID independientes; el documento conserva folio y periodo. Categorías/políticas, revisiones, aprobaciones, archivos/verificaciones, publicaciones, audiencias, reglas de lectura, consultas, confirmaciones y fotografías inmobiliarias se conservan por separado. Las versiones publicadas son inmutables y una confirmación pertenece a persona y versión. Modelo concreto: [dominio F3](57-document-domain.md).
