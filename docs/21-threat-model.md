# Modelo inicial de amenazas

Activos: identidades, relaciones institucionales, documentos/finanzas futuros, tickets/evidencias, auditoría, credenciales, backups y control institucional. Adversarios: visitante no autenticado, miembro con permisos insuficientes, cuenta comprometida, proveedor/operador privilegiado, dependencia maliciosa y documento con instrucciones hostiles.

```mermaid
flowchart TD
  Internet[Cliente no confiable] --> Edge[HTTPS / proxy futuro]
  Edge --> App[Servidor / políticas]
  App --> SQL[(PostgreSQL privado)]
  App -. futuro .-> Private[Archivos privados]
  Docs[Documento no confiable] -. futuro .-> Review[Extracción aislada / revisión humana]
  Review -. audiencia restringida .-> App
  SQL --> Backup[Copia privada / entorno aislado]
  Operator[Operador privilegiado] --> SQL
```

| Clase | Escenario | Control base/futuro | Verificación |
|---|---|---|---|
| Suplantación | Reutilizar invitación, enumerar correo, robar sesión | Invitación hash/un uso y MFA futuros; sin login publicado hoy | IDN-001/002 futuras |
| Manipulación | UPDATE/DELETE/bulk sobre auditoría | Trigger y privilegios; DB privilegiada fuera de garantía | AUD-006/007 reales |
| Repudio | Cambiar evidencia sin historial | Eventos append-only y versiones futuras; no firma probatoria | TKT/DOCU futuras |
| Divulgación | BOLA financiero/multiinstitución o enlace reenviado | DenyAll actual; audiencia por petición, cache y canal futuros | SEC-008; TEN futura |
| Denegación | Archivos enormes, brute force, consultas caras | Límites básicos; futuros rate limit, paginación, cuarentena | Tests por endpoint futuro |
| Privilegios | Sysadmin se asigna acceso de negocio; cuarta cuenta admin | Separar permisos, límite transaccional y emergencia auditada | IDN-002 futura |
| Inyección | SQL, XSS, prompt injection | ORM/parámetros, escape; IA sin tools y revisión futura | Tests de entradas futuras |
| Cadena de suministro | Paquete/imagen vulnerable | Lock, auditorías, fuentes oficiales, actualización | SEC-009; imagen pendiente |
| Pérdida | Backup corrupto o credenciales cautivas | Restore aislado y titularidad institucional | BAK-001–004 |

Confianza: cliente nunca autoriza; metadatos de documentos no dan instrucciones al sistema; red interna no sustituye autenticación DB; operador DB privilegiado puede alterar auditoría. Producción requiere revisión independiente, pruebas de penetración proporcional y revisión de privacidad; no se declara completada.


## Avance F1.2 — 6 de diciembre de 2026

Las amenazas específicas de credenciales, sesiones, vigencias, Excel privado y usuarios institucionales están ampliadas en 39-identity-validation-and-threats.md. TOTP no es resistente al phishing y los operadores privilegiados requieren controles institucionales independientes.

## Implementación documental F3 — actualización autorizada

Superficies F3: políticas cambiadas después de aprobar; archivos sustituidos; firmas obsoletas; bypass sintético; bombas PDF/ZIP/XML; referencias cruzadas; filtraciones en búsqueda y conteos; mezcla de ámbitos de dos roles; confirmación delegada; acceso después de cambio de titular; exportaciones desmedidas y fórmulas. Controles: revisión/hash/política exactos, verificación sobre bytes finales, guardias SQL, autorización actual, sandbox de extracción, presupuestos y texto literal Excel. Pruebas relevantes: `test_document_reporting_security.py`, `test_document_security.py`, `test_document_validation.py` y carreras `test_zzzzz_document_concurrency.py`. El operador privilegiado, el compromiso del host y la custodia externa quedan dentro de los riesgos explícitos.
