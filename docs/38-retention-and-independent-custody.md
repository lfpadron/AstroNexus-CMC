# Propuesta de retención y custodia — pendiente de aprobación

El inventario definitivo está en `reports/F1.2/retention-inventory.json`. Incluye los doce dumps y doce restauraciones iniciales, la fuente sintética anterior, los respaldos previos a migración y cada ejecución nueva, incluida preparación fallida. No se borró ninguno. No considerar esta propuesta aprobada ni programar limpieza automática.

| Clase | Conservación propuesta | Condición para cualquier retiro futuro |
|---|---|---|
| Baselines aceptadas, evidencia histórica, decisiones y resultados | Indefinida; repositorio institucional protegido | Nunca mediante limpieza operativa |
| Respaldo previo a migración | Hasta aceptación y dos restauraciones posteriores verificadas; conservar el asociado al corte aceptado | Autorización expresa y copia independiente verificada |
| Respaldo operativo futuro | 30 diarios, 12 mensuales y corte de cada cambio institucional | Política aprobada, minimización y requisitos legales definidos |
| Restauraciones de validación | 30 días después de aceptación; evidencia de verificación permanente | Confirmar que no son fuente ni única copia y autorización por UUID |
| Fuentes/artefactos sintéticos temporales | Hasta aceptación de la fase y resolución de fallos | Inventario, dependencias y autorización específica |
| Evidencias de fallas | Permanentes en el expediente técnico de la fase | No sustituirlas por el resultado de una repetición |
| Cargas Excel privadas vencidas | Ventana de 30 minutos; eliminación controlada de payload | Comando dedicado, no herramienta general de limpieza |
| Claves MFA y credenciales de demostración | Separadas; mientras existan datos dependientes | Verificar descifrado/rotación antes de retirar una clave |

El dry-run de retención debe enumerar rutas absolutas, UUID de bases, tamaño, hash, dependencias, última restauración y propuesta; no ejecutar DROP, Remove-Item ni restaurar sobre origen. Debe excluir explícitamente `.git`, informes, resultados, claves, bases operativas y volúmenes. Una autorización futura debe identificar exactamente cada elemento; esta fase no implementa un comando de borrado general.

Custodia futura: respaldos cifrados fuera de la laptop, copia institucional con responsables nombrados y acceso mínimo, inventario de claves separado, recuperación documentada por al menos dos custodios y prueba de restauración con sustitución temporal de responsables. Proteger Git mediante copias verificadas del repositorio y de tags aceptados; las claves no viajan en ese repositorio. Rotar claves exige recifrado comprobado y un periodo de convivencia sin pérdida de los respaldos retenidos.

La transferencia al cambiar comité debe registrar inventario, permisos, nombramientos, vigencias y responsables de custodia; revocar accesos anteriores y probar continuidad antes del cambio. No compartir cuentas. Las ceremonias, proveedores externos, almacenamiento en nube, política definitiva y autorización de limpieza permanecen pendientes. La restauración local con clave separada demuestra recuperación técnica en este equipo, no independencia de custodia.

## Implementación documental F3 — actualización autorizada

F3 conserva también cuarentena documental, revisiones, verificaciones, índices, volúmenes de firmas si se crearon y todas las copias de demostración/carga/restore. La caducidad lógica impide seleccionar archivos vencidos sin borrarlos físicamente. No se automatiza limpieza. Retención observada en `reports/F3/retention-inventory.json`; custodia externa y política institucional definitiva siguen pendientes. Guardar base y clave en la misma laptop no constituye custodia independiente.
