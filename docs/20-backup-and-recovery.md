# Respaldo y recuperación

Procedimiento local mínimo, exclusivamente datos sintéticos. No es plan productivo completo. Titularidad futura institucional; RPO/RTO y retención pendientes de aprobación. Propuesta inicial a evaluar: RPO 24h y RTO 4h, no compromiso validado.

1. Levantar DB, aplicar migraciones y grants según README.
2. Insertar evento sintético `foundation.checked` con `outcome=success`, sin datos personales. Las pruebas de operación lo hacen de forma controlada.
3. Seleccionar proveedor por proceso y ejecutar:

```powershell
$env:PODMAN_COMPOSE_PROVIDER = Join-Path $PWD '.venv/Scripts/podman-compose.exe'
uv run python scripts/backup_restore.py --engine podman
```

Docker equivalente: `uv run python scripts/backup_restore.py --engine docker` con motor Docker y su servicio DB inicializado. No probado implica pendiente.

El script toma snapshot de conteos y SHA-256 de filas ordenadas por tabla, hace `pg_dump -Fc`, guarda en `backups/` ignorado, crea DB nueva `restore_check_<uuid>`, restaura con `pg_restore --exit-on-error --no-owner --no-privileges`, compara tablas contra el origen antes y después. Falla si no hay evento sintético o difieren datos. Nunca acepta nombre de destino del usuario ni restaura sobre el origen; no borra DB ni volúmenes.

`reports/backup.json` conserva la evidencia histórica F0.1. Desde F0.2 el script escribe `reports/F0.2/regression/backup.json`: hora UTC, nombres técnicos, hash del dump, conteos/digests y preservación. No contiene filas, credenciales ni datos personales. La DB restaurada y dump se conservan para revisión; limpieza requiere autorización posterior. La copia contiene datos de aplicación: restringir acceso aunque sean sintéticos aquí. Inventario y política preliminar de conservación en `24-test-artifact-retention.md`.

La verificación exige ventana sin escrituras para comparar snapshots; con actividad concurrente puede fallar aun con dump consistente. No usar el procedimiento de comparación como promesa de backup online coordinado de múltiples recursos. Restore comprueba datos y estructura ejecutable; auditoría adicional de roles/grants, archivos S3 y secretos será necesaria para recuperación completa productiva.

Antes de producción: cifrado y custodia de claves, copias offsite con acceso mínimo, retención por categoría, monitoreo de fallos, simulacros periódicos en entorno aislado y restauración de permisos. Nunca dar por mitigado R20 por la mera existencia del dump.

## Extensión F1.1

La verificación actual compara datos de todas las tablas, incluidos UUID/estados, y esquema normalizado de restricciones, triggers, funciones y permisos operativos. pg_restore conserva ACL y usa --no-owner; no se restaura sobre el origen. Se conserva el respaldo previo a migración, intentos intermedios, restauración final y una base sintética de 250 consultorios con restauración independiente. Inventario nuevo en `reports/F1.1/retention-inventory.json`. No ejecutar limpiezas automáticas.


## Avance F1.2 — 6 de diciembre de 2026

F1.2 verifica una restauración aislada con usuarios, roles, cifrado MFA y clave separada. La política propuesta e inventario están en 38-retention-and-independent-custody.md y reports/F1.2/retention-inventory.json. No se ejecutó limpieza ni se validó custodia externa.

## Implementación documental F3 — actualización autorizada

La recuperación F3 incluye base, esquema, constraints, triggers, funciones, permisos, archivos privados y clave de cifrado. `tests/restore_document_demo.py` crea un restore nuevo, compara huellas y opera sobre una copia adicional del restore; conserva el destino exacto y nunca restaura sobre el origen. Verifica identidad/MFA, PDF exacto, lectura, permisos, búsqueda, exportación y continuidad de tickets. Una clave incorrecta debe impedir descifrado. Este ejercicio local no valida custodia independiente ni pérdida total del equipo. Evidencia: `reports/F3/restore-validation.json`.
