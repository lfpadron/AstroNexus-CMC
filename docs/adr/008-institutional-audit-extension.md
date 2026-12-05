# ADR-008 — Extensión institucional de AstroTrace

Estado: aceptada para F1.1, 2026-12-04. Complementa ADR-003 sin reescribirla.

Decisión: migraciones nuevas amplían eventos, entidades y canal. El trigger valida institución existente y pertenencia de entidad únicamente para nuevos eventos inmobiliarios. Conserva historia previa, timestamps del servidor y bloqueos append-only. Metadata tipada y acotada; auditoría y negocio comparten transacción y correlación.

Una FK global a Institution rompería UUID históricos opcionales/sintéticos; no se adopta. Tampoco se usa un identificador de usuario ficticio para administración local: actor_id nulo, canal local_admin e identidad humana sin verificar. Propietarios/superusuarios siguen fuera de la garantía de inmutabilidad ordinaria. Evidencia: RE-AUD-001…014, restauraciones y hashes históricos.
