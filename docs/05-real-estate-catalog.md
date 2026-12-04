# Catálogo inmobiliario — especificación F1.1/F1.3

Jerarquía aprobada: `Institution: Capital Medical Center → Campus: Revolución 1225 → Building: CMC → Floor: PB, 1…11 → Office`. No se precargan registros reales en F0.1.

`Floor`: UUID, nombre visible, orden explícito, estado. `Office`: UUID, identificador visible, piso, descripción opcional, estado. Ejemplo del mandato: N908 / Clínica Dermatológica Thanos; es ilustrativo y no se usa como dato real de prueba.

Ocupación médico-consultorio muchos a muchos; propiedad muchos a muchos con persona física o moral. `OfficeAssignment`, `OfficeOwnership`, `LegalEntityRepresentation` preservan vigencia temporal y responsables. No eliminar elementos con historial.

Disponibilidad efectiva = estado propio activo Y todos los ancestros activos. Inactivar un superior no sobrescribe estados inferiores; reactivar no reactiva descendientes previamente inactivos. Nuevas asignaciones comprueban disponibilidad dentro de transacción. Tickets, documentos y relaciones históricas conservan referencias.

Importación Excel futura: archivo en cuarentena, límites de tamaño/filas y tipos, normalización sin ejecutar fórmulas, validación completa con errores por fila, vista previa, duplicados por UUID y clave de negocio institucional, confirmación de lote e idempotencia. No implementar ahora ni introducir librerías Excel.

Integración con control de acceso por contrato en 12; no se inspeccionó ningún otro repositorio. La comparación real de esquemas está pendiente; no asumir correspondencia de claves ni catálogo maestro definitivo (DEC-010).
