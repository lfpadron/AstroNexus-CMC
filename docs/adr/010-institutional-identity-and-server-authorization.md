# ADR-010 — Identidad permanente y autorización en servidor

Estado: implementado dentro de DEC-017–024; interpretación técnica, no decisión institucional nueva.

Se reutiliza User UUID y se separan perfil, membresía, credencial, roles y relaciones temporales. Django mantiene sesiones en PostgreSQL; permisos explícitos se comprueban por petición y dentro de las transacciones sensibles. Los bloqueos siguen institución/usuario antes de filas de sesión o negocio para evitar carreras de revocación. No se introduce un proveedor externo ni autenticación provisional. Consecuencia: más consultas por petición, medidas localmente; los caches de permisos quedan fuera del alcance.
