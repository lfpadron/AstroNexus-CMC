# ADR-003 — Auditoría mínima con enforcement PostgreSQL

Estado: adoptado. Contexto: solo validación de modelo se evade con QuerySet/bulk/SQL. Decisión: metadatos cerrados, UUID, timestamp DB, trigger de inserción y trigger antimutación; rol runtime sin UPDATE/DELETE y sin DDL.

Consecuencias: migraciones de ampliación requieren revisión, no se admite texto libre; triggers no protegen contra propietario/superusuario. No firmas ni custodia criptográfica. Restaurar por INSERT es posible; no revertir protección ni truncar auditoría en procedimientos ordinarios. Tests PostgreSQL prueban vías de evasión.
