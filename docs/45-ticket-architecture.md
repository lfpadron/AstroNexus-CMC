# Arquitectura de tickets F2

AstroNexus CMC conserva el monolito modular Django/PostgreSQL. `apps.tickets` depende de identidad, catálogo, relaciones institucionales y AstroTrace; esos módulos no obtienen facultades de negocio por administrar cuentas. La interfaz privada es HTML semántico con formularios confirmados y una API interna `/api/v1/tickets/`. El sitio Astro permanece independiente.

Los servicios de dominio ejecutan comandos explícitos. La interfaz y la API comparten formularios, autorización y servicios; ninguna acepta del cliente actor, institución, timestamps, folio, número de ciclo ni estados arbitrarios. Los errores por versión obsoleta requieren revisar el ticket. La lectura vuelve a aplicar el ámbito vigente y las mutaciones lo comprueban dentro de la transacción.

```mermaid
flowchart LR
  Portal[Portal privado] --> Commands[Comandos de tickets]
  API[API v1] --> Commands
  Commands --> Identity[Identidad y autorización temporal]
  Commands --> Registry[Relaciones institucionales vigentes]
  Commands --> PG[(PostgreSQL)]
  Commands --> Audit[AstroTrace de solo adición]
  Commands --> Files[Archivos privados cifrados]
```

El bloqueo institucional de identidad precede al bloqueo de fila del ticket; los comandos locales de disponibilidad inmobiliaria participan en ese orden. Se revalidan permisos después de esperar. PostgreSQL impide referencias cruzadas, borrado y truncado del historial, cambios de identidad permanente, ciclos simultáneos y cadenas temporales incoherentes. Los triggers no sustituyen la autorización de negocio del servidor ni impiden que un operador privilegiado altere el motor.

La secuencia de folios se bloquea en la misma transacción institucional. Esta decisión limita paralelismo entre operaciones de una institución y se registra como riesgo de capacidad. No se agregan colas, trabajadores, Redis, Celery ni servicios externos.

## Modelo

```mermaid
erDiagram
  ServiceTicket ||--|{ TicketCycle : conserva
  ServiceTicket ||--|{ TicketTransition : ordena
  TicketCycle ||--o{ TicketEntry : contiene
  TicketCycle ||--o{ TicketAssignment : recibe
  TicketEntry ||--o{ TicketAttachment : publica
  StagedAttachment ||--o| TicketAttachment : consume
  ServiceTicket ||--o{ TicketInformationRequest : solicita
  ServiceTicket ||--o{ TicketRelation : relaciona
  ServiceTicket ||--o{ TicketNotification : notifica
  TicketMandate ||--o{ ServiceTicket : autoriza_origen
```

Las migraciones F2 son aditivas. Las migraciones históricas, informes y exportaciones previas permanecen protegidos por huellas. La demostración se ejecuta en una base `f2_demo_*` independiente. Consultar [operación local](53-local-ticket-operations.md), [autorización](48-ticket-authorization.md) y [validaciones](55-ticket-validation-and-limitations.md).

## Contrato interno REST v1

Todas las rutas siguientes tienen prefijo `/api/v1/tickets/`. Se exige sesión institucional vigente; los POST requieren CSRF. No hay registro público, tokens móviles ni clientes PWA en F2. Los campos desconocidos se rechazan. La institución y el actor se obtienen exclusivamente de la sesión.

| Método y ruta | Entrada / salida |
|---|---|
| `GET /` | Filtros autorizados y `page`, `limit` (25 predeterminado, máximo 100); `count`, `page`, `limit`, `next_page`, `results` |
| `POST /` | `title`, `description`, `area_id`, `priority`, `location_kind`, ubicación aplicable, `request_key` UUID y `confirm`; representación o mandato opcional explícito; devuelve 201 |
| `GET /{id}/` | Identidad permanente, folio, estado, versión, área, prioridad, ubicación conservada, ciclo vigente y timestamps; conteos de historial |
| `GET /{id}/history/{kind}/` | `cycles`, `transitions`, `entries`, `attachments`, `assignments`, `information_requests` o `relations`; paginación y privacidad del recurso |
| `POST /{id}/commands/{action}/` | `expected_version`, `confirm` y campos propios del comando; devuelve estado y versión actualizados |
| `GET /metrics/` | Indicadores del conjunto filtrado y autorizado, sin inventar datos ausentes |
| `GET /alerts/` | Alertas mínimas paginadas, con nueva comprobación de visibilidad |
| `GET /{id}/evidence/{attachment_id}/` | Descarga privada saneada; permiso actual y `no-store` |
| `POST /export/` | Filtros, `confirm: true`, `include_internal` booleano opcional; XLSX sujeto a permisos y límites |

Comandos: `claim`, `assign`, `transfer`, `priority`, `progress`, `internal-note`, `request-information`, `respond-information`, `finish-information`, `resolve`, `rebound`, `accept`, `cancel`, `relate`, `upload`, `restrict`. Los formularios de `apps.tickets.forms` definen su esquema cerrado. Por ejemplo, una resolución envía `{"expected_version": 4, "confirm": true, "solution": "Se completó la reparación sintética."}` a `commands/resolve/`. Una transferencia exige `area_id` y `reason`; no transporta al responsable anterior. `upload` utiliza multipart y entre uno y cinco archivos.

Errores: 400 para entrada inválida, 403 para permiso o CSRF rechazado y 409 para versión o integridad en conflicto. Las lecturas y descargas privadas no admiten caché. Fechas persistidas UTC, presentación México; el cliente no suministra timestamps de hechos. Las pruebas de contratos, autorización, CSRF, paginación, exportación y archivos están enlazadas en la matriz de validaciones.
