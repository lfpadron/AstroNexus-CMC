# Catálogo inmobiliario — especificación F1.1/F1.3

Jerarquía aprobada: `Institution: Capital Medical Center → Campus: Revolución 1225 → Building: CMC → Floor: PB, 1…11 → Office`. No se precargan registros reales en F0.1.

`Floor`: UUID, nombre visible, orden explícito, estado. `Office`: UUID, identificador visible, piso, descripción opcional, estado. Ejemplo del mandato: N908 / Clínica Dermatológica Thanos; es ilustrativo y no se usa como dato real de prueba.

Ocupación médico-consultorio muchos a muchos; propiedad muchos a muchos con persona física o moral. `OfficeAssignment`, `OfficeOwnership`, `LegalEntityRepresentation` preservan vigencia temporal y responsables. No eliminar elementos con historial.

Disponibilidad efectiva = estado propio activo Y todos los ancestros activos. Inactivar un superior no sobrescribe estados inferiores; reactivar no reactiva descendientes previamente inactivos. Nuevas asignaciones comprueban disponibilidad dentro de transacción. Tickets, documentos y relaciones históricas conservan referencias.

Importación Excel autorizada en F1.1: límites ZIP/XML/filas y tipos, sin fórmulas, validación/dry-run por torre UUID; identificador único normalizado dentro de la torre, incluido inactivo. Plan recalculado contra archivo/estado actual, confirmación y transacción única con auditoría. Ausentes sin cambios; descripción vacía conserva la anterior. Renombrados y movimientos explícitos por UUID, sin traslado entre torres (DEC-012–016).

Integración con control de acceso por contrato en 12; no se inspeccionó ningún otro repositorio. La comparación real de esquemas está pendiente. DEC-010 ratificada: AstroNexus será maestro únicamente cuando la integración esté completada, validada y autorizada. No asumir correspondencia de claves ni efectuar integración inmediata. DEC-009 ratifica varios representantes personales por persona moral, con atribución individual.

Bootstrap controlado de CMC, campus Revolución 1225, torre CMC y doce pisos PB/1–11. No interpreta campus como dirección postal ni crea consultorios. Repetición verifica discrepancias, conserva UUID, cambios legítimos e inactividad. Administración real solo local hasta F1.2.


## Avance F1.2 — 6 de diciembre de 2026

F1.2 agrega administración web autorizada e intercambio Excel privado sobre las mismas primitivas F1.1. Véase 36-private-portal-and-excel.md; no se agregaron relaciones de titularidad ni integración física.
