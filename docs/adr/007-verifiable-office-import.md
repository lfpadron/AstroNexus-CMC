# ADR-007 — Importación con plan verificable

Estado: aceptada para F1.1 por DEC-013 y DEC-014, 2026-12-04.

Decisión: XLSX restringido y versionado; dry-run sin writes; comprobante JSON y Markdown con hashes; aplicación confirmada que vuelve a leer el archivo y reconstruye el plan bajo bloqueo del edificio. Todo negocio y auditoría se confirma atómicamente. Ausencias conservadas; vacíos de descripción conservados salvo opción explícita; identidad y piso no se infieren.

No se confía en valores ejecutables dentro del JSON. La huella no es firma digital ni autentica al operador local; comprueba integridad y vigencia del comprobante frente a un cálculo nuevo. Alterar el archivo o contexto exige repetir revisión. Los límites ZIP/XML y las celdas literales reducen riesgos de archivos hostiles e inyección al exportar. openpyxl y defusedxml evitan incorporar una plataforma de procesamiento de fases futuras.

Consecuencia: el operador conserva archivo y plan hasta la aplicación; las huellas conservadoras invalidan planes ante cambios del mismo edificio. Evidencia: XLS-001…030, RE-AUD-009 y escenario sintético de 250 filas.
