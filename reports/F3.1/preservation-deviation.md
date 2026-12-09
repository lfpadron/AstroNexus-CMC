# Desviación de preservación — auditoría original

Estado del criterio «base original idéntica»: **FAIL**. Requiere revisión expresa del responsable; no se presenta como preservación completa.

La primera regresión completa ejecutó el caso histórico `SEC-008 / BAK-001–004` de `tests/test_operations.py`. Esa prueba conectaba directamente a la base configurada en `.env`, insertaba un evento sintético `foundation.checked` y después verificaba su respaldo/restauración aislada. Así pasó de 59 a 60 eventos de auditoría en `astronexus_cmc`, a las 20:31:35.370192 UTC del 9 de diciembre de 2026. El evento es de sistema, sin cuenta, ticket ni documento nuevo. El reporte de respaldo de ese intento quedó en `reports/F3/runs/backup-20261209T203236Z-fba9e511/backup.json`; se conserva incluso aunque su fase no sea la correcta para evidencia nueva.

El control final detectó la diferencia. Se interrumpió la repetición antes de volver a ejecutar ese caso. La prueba ahora crea primero una base `test_f3_operations_<uuid>`, aplica permisos e inserta el evento allí, restaura a otro destino nuevo y verifica que los hashes de la base original no cambiaron. Conserva su ID, sus aserciones de permisos y restauración, y agrega la comprobación del origen.

No se borró ni reescribió el evento agregado, no se retiraron triggers y no se alteró la auditoría histórica. La comparación de los 59 registros previos conserva exactamente el hash inicial `6e7f83d97fd943920e76fcef246a79e4f61d329c9ceef39cc50d6d4e12db5051`. Las demás tablas originales, sus restricciones/triggers/funciones/permisos, las fuentes F2/F3 y todos los archivos históricos inspeccionados conservaron sus hashes.

Evidencia: [control de integridad](integrity-check.json), los intentos inmutables `original-audit-preservation.json` dentro de `runs/`, y el caso histórico corregido en [validations.json](validations.json). La ausencia de pérdidas no convierte en PASS el requisito más estricto de no modificar el origen. No se propone una eliminación correctiva.
