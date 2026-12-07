# ADR-015 — Importación integral y referencias de interoperabilidad

Estado: adoptado para F1.3, 6 de diciembre de 2026. Interpretación técnica de DEC-026 y DEC-029 y del mandato de importación atómica; no añade autoridad institucional.

Se conserva openpyxl y el motor de consultorios aprobado. Las nuevas hojas utilizan referencias institucionales estables más claves foráneas reales al aplicar. No se usa nombre, RFC o correo como identidad y no se fusionan registros automáticamente.

Se construye un estado propuesto completo antes de mutar negocio. El recibo vincula actor, institución, modalidad, torre, archivo y contexto. La aplicación reconstruye el plan bajo bloqueo institucional y confirma huellas, permisos y vigencias. La fila de institución también se bloquea para serializar escritores locales F1.1 que no utilizan bloqueos de identidad. Un recibo usado o vencido no se reutiliza.

Toda escritura y auditoría ocurre en una transacción PostgreSQL. Un error en una hoja posterior revierte incluso consultorios creados anteriormente. Los triggers diferidos siguen vigentes y se verifican en los límites del servicio; no se desactivan para importar ni para preparar demostraciones.

Los cambios complejos de relaciones quedan fuera del lote idempotente y requieren una operación individual con motivo y revisión privada. Las ausencias conservan datos. La compatibilidad de exportación no equivale a autorización para importar en otra institución: el contexto del libro debe coincidir.

Costes: la revisión conservadora invalida un plan cuando cambia el contexto institucional pertinente, aun si la fila editada parecía independiente. Los lotes grandes requieren medición local de tiempo y memoria. No se infiere capacidad productiva de una demostración.
