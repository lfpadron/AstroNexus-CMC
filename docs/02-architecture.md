# Arquitectura

Monolito modular Django 5.2 LTS/Python 3.14, REST versionada, PostgreSQL, portal privado con Templates y futuras interacciones HTMX; Astro estático independiente. Módulos futuros se añadirán cuando tengan entregables, sin directorios vacíos.

```mermaid
flowchart LR
  Visitor[Visitante] --> Static[Astro estático]
  Member[Usuario futuro] --> Private[Django Templates + HTMX futuro]
  Mobile[Flutter futuro] --> API[REST /api/v1/]
  Private --> Domains[Monolito modular]
  API --> Domains
  Domains --> DB[(PostgreSQL)]
  Domains --> Audit[Auditoría transversal]
  Audit --> DB
  Domains -. contrato futuro .-> Jobs[Celery / Redis]
  Domains -. contrato futuro .-> Files[S3 privado]
```

**Implementado:** apps `core` y `audit`, usuario inicial, salud, demo Templates, configuración separada, logs JSON sin contenido libre, roles PostgreSQL y sitio Astro. **Preparado:** contratos de dominios y configuración `institution.json`. **No implementado:** APIs de negocio, autorización institucional, colas, storage, MFA, autenticación de interfaz, multitenencia comercial.

Las APIs futuras no se comunicarán entre sí por HTTP dentro del monolito: servicios de dominio explícitos y transacciones. Evitar imports circulares y acceso directo entre detalles internos. Auditoría relevante en la misma transacción de negocio; outbox transaccional futuro para notificaciones, sin broker actual.

## Delimitación institucional

Identidad global con UUID, relaciones `InstitutionMembership` futuras, `institution_id` obligatorio en agregados de negocio, consultas filtradas por membresía verificada en servidor. Los UUID evitan dependencias de correos/folios, no sustituyen autorización. Nunca aceptar institución o audiencia desde cliente sin comprobación.

Antes de segunda institución: implementar membresías, contexto institucional en servicios, restricciones compuestas y validación de relaciones; pruebas de BOLA entre dos instituciones en API/exports/jobs/adjuntos; separación de claves de caché y storage; revisión de backups, delegaciones y operadores; considerar RLS con roles operativos. Nada de ello se declara implementado. UUID de institución en auditoría es opcional mientras solo se registran eventos de sistema.

Producción futura: Ubuntu, Nginx, HTTPS y servidor WSGI apropiado; no usar `runserver` ni el servidor estático Python de esta demo. Sin Kubernetes, event sourcing integral ni acceso al socket desde aplicaciones.

## Portal institucional F0.2

Astro genera cuatro páginas estáticas y `robots.txt` desde una sola configuración raíz, `institution.json`, validada con `institution.schema.json`. Componentes comunes Header, Footer, InstitutionalImage y Contact; layout con semántica, tokens, metadatos y aviso DEMO. El navegador no recibe JavaScript propio ni llama a Django/PostgreSQL. La validación PUBLICATION exige recursos, datos y autorización completos; no despliega. Las opciones de composición no implementan un CMS ni multitenencia. Detalles y encabezados futuros: [22-institutional-website.md](22-institutional-website.md), ADR-005.

## Implementación F1.1

`apps.real_estate` concentra modelos, consultas, servicios transaccionales, Excel y adaptadores CLI/API. AstroTrace se extiende por migraciones nuevas. El proveedor de demostración no depende del ORM. La API usa DenyAll explícito. No se añadieron Celery, Redis, S3, HTMX, IA ni Flutter.


## Evolución autorizada F2

F2 incorpora apps.tickets, servicios transaccionales y comando Django idempotente; sin brokers ni infraestructura nueva. Diseño detallado en docs/45-ticket-architecture.md.

## Implementación documental F3 — actualización autorizada

El monolito agrega `documents` y `file_security`; este último comparte verificación exacta con evidencias F2. PostgreSQL conserva permisos, snapshots y búsqueda española; el almacenamiento local cifrado permanece fuera del sitio público. El proceso de extracción tiene límites de CPU temporal, memoria y salida. No se agregaron Redis, Celery, S3, IA ni servicios de notificación. Véanse [arquitectura F3](56-document-architecture.md) y ADR-023–027.
