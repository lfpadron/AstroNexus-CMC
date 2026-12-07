# ADR-018 — Transacciones y orden de bloqueos

Estado: adoptado para F2, amplía el bloqueo de autorización F1.2/F1.3.

Revocar permisos, terminar relaciones o transferir un ticket mientras otra operación valida datos puede dejar decisiones basadas en información obsoleta.

El servidor toma primero el bloqueo institucional de identidad y después el ticket. Revalida sesión, permisos, relaciones, área, estado y versión dentro del bloqueo. La disponibilidad inmobiliaria local participa en ese mismo orden. Triggers de tickets también toman el bloqueo institucional y conservan integridad para SQL directo.

Consecuencia: las carreras tienen un orden comprometido verificable. No se promete que una revocación deshaga una operación ya completada. Se mide espera real con conexiones independientes, ambos órdenes y estado final. Mantener un bloqueo durante exportaciones limita concurrencia; una estrategia futura de snapshots requeriría preservar la revocación efectiva y nuevas pruebas.
