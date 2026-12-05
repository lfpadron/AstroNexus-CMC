# ADR-006 — Identidad, jerarquía y disponibilidad inmobiliaria

Estado: aceptada para F1.1 por DEC-012 y DEC-015, 2026-12-04.

Problema: un identificador visible puede repetirse en torres distintas y cambiar durante la vida del espacio. La duplicación de edificio y piso en Office puede producir relaciones incompatibles si solo se valida en formularios.

Decisión: UUID permanente; unicidad normalizada por ámbito incluso en inactivos; FK compuesta para piso/edificio, padres superiores inmutables y cambios explícitos por servicio. Estado efectivo derivado con joins o prefetch; los estados hijos no se reescriben. Bloqueos jerárquicos compartidos en ancestros y exclusivos por edificio.

Alternativas descartadas: unicidad global del consultorio, regex N908 obligatoria, validación únicamente en Python, cascadas de eliminación y propagación de estados. Consecuencias: movimientos entre torres no disponibles; un cambio administrativo de estructura requiere otra decisión y migración, y el bloqueo de un edificio serializa sus mutaciones. Evidencia: CAT-001…026 y pruebas PostgreSQL directas/concurrentes.
