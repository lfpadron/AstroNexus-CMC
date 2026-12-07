# AstroNexus CMC — resultados F1.3A–E

Producto de Astrogato Labs. Fecha local de cierre: 6 de diciembre de 2026 (America/Mexico_City). Evidencias con timestamps UTC.

## 1. Resumen ejecutivo

**WARNING — candidato local F1.3A–E listo para revisión.** Se implementó padrón independiente de cuentas, relaciones inmobiliarias temporales, comité, autorización por consultorio, portal e intercambio Excel. Pasaron 328 pruebas únicas: 229 históricas y 99 nuevas. No hay fallos críticos finales pendientes; permanecen revisión humana F1.3, custodia externa y preparación productiva. F2 no se inició. Este sistema no es un expediente clínico.

## 2. Estado inicial

Se inspeccionó el estado real antes de editar: HEAD `658f28e5e14c33423ac59f0fb01712f19f33fe98`, candidato funcional F1.2 `193b3f42ca2ee579cdc59e0228ba82d706420a24`, cierre aceptado `fea85df6eff18dbf8e3b410cea62a0bbbd282643`. Había una evidencia F1.2 no rastreada, conservada sin incorporarla al commit. Inventario inicial: 507 archivos protegidos, 25 archivos de migración histórica, 19 dumps, seis claves y 26 bases no test de este proyecto. [Inspección](reports/F1.3/initial-inspection.json).

## 3. Baseline-f1.2

La etiqueta anotada local `baseline-f1.2` apunta a `fea85df6eff18dbf8e3b410cea62a0bbbd282643`; objeto de etiqueta `cf2482dfd77759ce279f73bf9fa4b14c35bcb60e`. Su cierre respecto del candidato F1.2 solo contiene documentación y evidencia. Se conservaron etiquetas anteriores. La aceptación con reservas procede del mandato del responsable, no de una inferencia del agente. [Manifiesto](reports/F1.3/baseline-manifest.json).

## 4. Integridad histórica

**PASS.** Se verificaron SHA-256 de los 557 elementos protegidos iniciales (507 archivos, 25 migraciones, 19 dumps y seis claves): cero discrepancias. No se reescribieron resultados ni outputs anteriores. Se conservaron todas las bases iniciales y los fallos intermedios. [Integridad](reports/F1.3/integrity-check.json).

## 5. Preservación del catálogo original

**PASS.** La base original conserva exactamente 17 consultorios y cero usuarios; los hashes del catálogo coinciden con la inspección inicial. Se aplicaron únicamente migraciones/grants autorizados, sin cargar el escenario sintético en origen. Las 250 altas de demostración se ejecutaron en una base nueva aislada. [Huella del catálogo](reports/F1.3/integrity-check.json).

## 6. Aceptación humana F1.2

Se registra por separado la aprobación comunicada por el responsable para lector de pantalla y la comprobación declarada de alto contraste. Esta última no sustituye medición numérica completa. Se conservan doce comprobaciones humanas pendientes y el alcance parcial del contraste. No se inventaron observador, dispositivo, navegador ni fecha; ninguna aprobación se transfirió a F1.3. [Registro](reports/F1.3/f12-acceptance-and-accessibility.json).

## 7. Ratificación DEC-025 a DEC-032

Ratificadas y documentadas en [decisiones](docs/17-decision-register.md): porcentaje opcional; personas sin cuenta; vigencia temporal; facultades explícitas; cambios con historia; lotes sin invitaciones; comité temporal; privacidad desactivada por defecto. Commit de ratificación `79b1602`. Las decisiones DEC-001–024 se conservaron.

## 8. Interpretaciones técnicas adicionales

ADR-013 reutiliza PersonProfile con usuario opcional; ADR-014 adopta intervalos [inicio, fin), resolver por origen y revisiones privadas de solo adición; ADR-015 fija referencias normalizadas, hojas auxiliares y aplicación integral. Las referencias permanentes son ASCII de 1–40 caracteres; los UUID siguen siendo identidad interna. La revisión dura 30 minutos y la corrección de relaciones requiere formulario individual y motivo. Son interpretaciones técnicas documentadas, no nuevas decisiones institucionales implícitas. [ADR](docs/adr/013-registry-without-accounts.md).

## 9. Padrón de personas

**PASS.** PersonRecord representa una persona de una institución aun sin User, correo ni credenciales. Reutiliza perfil y especialidades; referencia y UUID son permanentes. La coincidencia de nombre/correo no fusiona personas. La demostración registra 400 personas y solo 15 usuarios sintéticos previamente preparados.

## 10. Vinculación persona/cuenta

**PASS.** Selección explícita y confirmación de identidad; conserva UUID, contraseña y MFA. Una cuenta con perfil se incorpora reutilizándolo explícitamente; no se fusionan dos perfiles por similitud. Pruebas incluyen colisión/cambio de correo, suspensión/reactivación y cuenta activa con MFA. LINK-001/002/003 en [validaciones](reports/F1.3/validations.json).

## 11. Personas morales

**PASS.** LegalEntity tiene identidad institucional propia y permanece separada de Company de servicios. Puede tener múltiples titularidades y representantes, sin crear una cuenta de persona moral. Formularios, importación y restricciones institucionales validados.

## 12. Titularidad

**PASS.** OfficeOwnership exige exactamente un titular físico o moral. Varias filas representan copropiedad, con fechas y referencia administrativa. No concede roles, voto ni acceso físico. Se preservan titularidades históricas y UUID; cambios sensibles requieren revisión con motivo.

## 13. Porcentajes

**PASS.** Porcentaje opcional; desconocido se conserva vacío. Si se informa, debe ser mayor que cero y hasta 100, con cuatro decimales. La suma de participaciones informadas coincidentes no puede exceder 100. No se infiere porcentaje faltante ni coeficiente de indiviso. Servicios, Excel, SQL directo y carrera concurrente lo comprueban.

## 14. Representación

**PASS.** LegalRepresentation une persona y persona moral con periodo, facultades y ámbito ALL/SELECTED. El acceso resulta de la intersección con titularidades vigentes de esa persona moral. No habilita inmuebles ajenos a ella ni transfiere la titularidad al representante.

## 15. Facultades

**PASS.** Catálogo cerrado VIEW_REPRESENTED_OFFICES y VIEW_OWNERSHIP_RELATIONSHIPS; no se interpretan textos libres como permisos. La selección de consultorios se almacena normalizada. Vacío o facultad desconocida se rechaza. Al terminar o retirar una representación desaparece ese origen de autorización.

## 16. Ocupación

**PASS.** OfficeAssignment admite OWNER_OCCUPANT, TENANT y AUTHORIZED_OCCUPANT con relaciones muchos a muchos. OWNER_OCCUPANT requiere titularidad personal que cubra todo el periodo. La ocupación no depende de profesión, no crea contratos ni credenciales de acceso físico.

## 17. Vigencias

**PASS.** Instantes UTC y presentación America/Mexico_City. Inicio inclusivo, fin exclusivo y fin opcional. Se comprueban pasado, presente, futuro, duplicados y solapamientos incompatibles. Un catálogo inactivo permanece visible como no disponible y deniega nuevas ocupaciones operativas.

## 18. Autorización inmobiliaria

**PASS.** Se separan permisos funcionales y relaciones inmobiliarias. Denegación por defecto en servidor; la colección propia se construye desde la persona vinculada al usuario actual, con deduplicación y todos los orígenes vigentes. Administrar cuentas no implica permisos de negocio. [Matriz de 135 resultados](reports/F1.3/permission-matrix.json).

## 19. Revocación

**PASS.** Sesión, membresía, cuenta, roles, permisos y periodos se reevalúan. Revocación de representación, fin de ocupación, cambio de catálogo/relación y permiso retirado invalidan acceso o revisión. Si existe otro origen vigente, se conserva únicamente ese acceso. Las pruebas ordenadas usan conexiones PostgreSQL independientes.

## 20. Comité

**PASS.** CommitteeAppointment condiciona COMMITTEE_MEMBER para atribuciones no propias. Rol sin nombramiento vigente deniega; un nombramiento sin rol tampoco concede. No se trasladan límites de cuatro nombramientos/tres habilitaciones administrativas al comité. Otros roles y derechos propios sobreviven al vencimiento. DEC-031 justifica la evolución documentada de fixtures históricos.

## 21. Privacidad

**PASS en alcance local automatizado.** Formularios, revisión, archivos y exportaciones requieren autorización. Los archivos privados se cifran fuera del sitio público; reportes distribuidos contienen datos exclusivamente sintéticos. AstroTrace recibe tipos, UUID, conteos y huellas permitidos; no cuerpos de filas, credenciales ni datos clínicos. El historial privado de relaciones conserva solo datos administrativos necesarios.

## 22. Preferencias de directorio

**PASS.** Seis preferencias propias comienzan desactivadas y se guardan sin publicar datos. No se implementó directorio general operativo ni público. La API y las vistas propias no revelan padrón ajeno.

## 23. Portal administrativo

**PASS.** Listas paginadas, altas, detalles, validación, vínculos de cuenta, invitación individual, titularidad, representación, ocupación, comité e historial. Se conservaron navegación institucional y controles F1.2. El formulario de representantes con 251 casillas requiere evaluar facilidad de uso humana (R46). [22 capturas](reports/F1.3/screenshots-manifest.json).

## 24. Mis consultorios

**PASS.** Consulta de propietario, representante y ocupante, agrupada por consultorio; estado de disponibilidad, origen y periodo. Pantallas de colección vacía, escritorio y móvil comprobadas. API de detalle rechaza un UUID ajeno y parámetros de sustitución de identidad.

## 25. Centro de importaciones

**PASS.** `/portal/registry/exchange/` ofrece siete modalidades con plantilla, carga/simulación, errores, diferencias y aplicación confirmada. Descargas reales verificadas por navegador. La corrección `getAttribute(action)` evita que el campo action oculte la acción del formulario. Se conserva CSRF, origen y transporte privado con JavaScript.

## 26. Importación de consultorios

**PASS.** Se reutilizó el motor F1.1 con sus cuatro columnas, torre/contexto y controles; el libro integral tiene un adaptador interno determinista. No se reemplazó el motor histórico. Para importar: seleccionar Consultorios y torre, descargar plantilla, completar, simular, revisar y confirmar; nunca aplicar una revisión con errores.

## 27. Plantillas descargables

**PASS: siete plantillas vacías.** Instrucciones, catálogos, campos y ejemplos separados; identificadores como texto. Se revisaron visualmente 13 vistas renderizadas. Los archivos entregados están ligados a la demostración; para otra institución deben descargarse de nuevo. [Manifiesto con versión, hash y compatibilidad](reports/F1.3/templates-manifest.json).

| Modalidad | Plantilla |
|---|---|
| offices | [AstroNexus-CMC-consultorios-v1.xlsx](outputs/F1.3/runs/20261207T000231Z-cd523b60/templates/AstroNexus-CMC-consultorios-v1.xlsx) |
| persons | [AstroNexus-CMC-personas-v1.xlsx](outputs/F1.3/runs/20261207T000231Z-cd523b60/templates/AstroNexus-CMC-personas-v1.xlsx) |
| legal_entities | [AstroNexus-CMC-personas-morales-v1.xlsx](outputs/F1.3/runs/20261207T000231Z-cd523b60/templates/AstroNexus-CMC-personas-morales-v1.xlsx) |
| ownership | [AstroNexus-CMC-titularidad-v1.xlsx](outputs/F1.3/runs/20261207T000231Z-cd523b60/templates/AstroNexus-CMC-titularidad-v1.xlsx) |
| representatives | [AstroNexus-CMC-representantes-v1.xlsx](outputs/F1.3/runs/20261207T000231Z-cd523b60/templates/AstroNexus-CMC-representantes-v1.xlsx) |
| occupants | [AstroNexus-CMC-ocupantes-v1.xlsx](outputs/F1.3/runs/20261207T000231Z-cd523b60/templates/AstroNexus-CMC-ocupantes-v1.xlsx) |
| integral | [AstroNexus-CMC-importacion-integral-v1.xlsx](outputs/F1.3/runs/20261207T000231Z-cd523b60/templates/AstroNexus-CMC-importacion-integral-v1.xlsx) |

[Archivos sintéticos](outputs/F1.3/runs/20261207T000231Z-cd523b60/examples): siete exportaciones compatibles y `integral-synthetic.xlsx` con el lote inicial.

## 28. Importaciones individuales

**PASS.** Personas, personas morales, titularidad, representantes y ocupantes resuelven referencias institucionales existentes. Campos opcionales vacíos conservan valores; ausencia de fila no elimina ni revoca. Cambios complejos de relaciones son individuales con motivo. El importador no acepta roles ni privilegios administrativos.

## 29. Importación integral

**PASS.** Lote inicial aplicado de 1602 filas relacionadas (incluye hojas auxiliares); 400 personas finales, 30 entidades, 250 consultorios nuevos, 300 titularidades iniciales, 60 representaciones y 450 ocupaciones iniciales. Usuarios antes/después: 15/15; no invitaciones automáticas. Reimportación idempotente y exportación compatible verificadas.

## 30. Dependencias entre hojas

**PASS.** Orden consultorios → personas → personas morales → titularidad → representantes/facultades/selección → ocupantes. Especialidades adicionales normalizadas. El plan valida todas las referencias antes de la transacción; entidades inexistentes, duplicadas, ambiguas o extranjeras se rechazan.

## 31. Dry-run

**PASS.** Errores por hoja/fila y diferencias reconstruidas para la sesión autorizada. No cambia negocio; puede generar recibo privado y auditoría técnica. Se vincula usuario, institución, modalidad, torre, hash de archivo, contexto y plan. Vencimiento, alteración o cambio relevante obliga a repetirlo.

## 32. Aplicación transaccional

**PASS.** Se revalidan permisos y contexto bajo transacción/serialización institucional. Consume la revisión una sola vez. Toda la aplicación y auditoría de negocio se confirman juntas. Carrera de dos aplicaciones del mismo recibo produce una confirmación y un rechazo.

## 33. Rollback

**PASS.** Inyección de fallo después de crear dependencias revierte íntegramente el lote y su auditoría; también falla de auditoría revierte persona/perfil. Errores semánticos no persisten negocio. [Importación y rollback](reports/F1.3/import-validation.json).

## 34. Exportaciones

**PASS.** Se separan formato compatible y consulta vigente/histórica no importable. Control de permiso/ámbito, texto literal contra fórmulas y ausencia de datos de autenticación. Las exportaciones reales no deben guardarse en Git; todas las entregadas son sintéticas.

## 35. Invitaciones posteriores

**PASS.** Flujo individual explícito F1.2, identidad comprobada y roles ordinarios autorizados. El lote no invita, crea usuarios ni habilita privilegios. Cuenta activa exige sus credenciales/MFA existentes, sin sobrescribirlos.

## 36. API

**PASS.** `/api/v1/registry/my-offices/` y detalle GET propio con permisos definitivos probados, respuestas privadas/no-store y denegación de modificaciones. No se abrió CRUD administrativo general ni autorregistro. IDOR, filtros manipulados y vista vacía cubiertos.

## 37. Auditoría

**PASS.** AstroTrace ampliado mediante migraciones nuevas; binding institucional, actor/entidad y lista cerrada de metadatos comprobados por SQL directo. UPDATE/DELETE/TRUNCATE ordinarios rechazados. RelationshipRevision conserva anterior/posterior y motivo sin reemplazar la bitácora. No se afirma inviolabilidad ante operadores privilegiados.

## 38. Seguridad PostgreSQL

**PASS.** PostgreSQL 17.12 real. Nueve migraciones nuevas, 25 archivos históricos intactos. Restricciones, triggers y servicios rechazan cruce de instituciones, cambio de identidad, titulares inválidos, porcentajes, periodos y borrado. Roles de propietario/migración y runtime separados; runtime carece de DELETE/TRUNCATE y de UPDATE de revisiones.

## 39. Concurrencia

**PASS: 26 casos**, 13 F1.3 más ocho de identidad y cinco de catálogo. Incluyen referencias, vínculos, duplicados, suma porcentual, ocupación, representación, revisión simultánea, revocación, cambios y vencimiento. Se conservan IDs de conexiones y resultados; los seis casos ordenados no prometen cobertura de todo intercalado. [Resultados](reports/F1.3/concurrency-results.json).

## 40. Matriz de permisos

**PASS: 135 combinaciones observadas**, siete roles, 19 permisos y dos estados adicionales de nombramiento; además autenticación reciente para mutación. Cada resultado conserva esperado/observado. Las pruebas de servidor complementan el inventario declarativo. [Matriz](reports/F1.3/permission-matrix.json).

## 41. Accesibilidad

**PASS automatizado; NOT RUN revisión humana F1.3.** 22 capturas y 22 análisis axe sin violaciones detectadas, pruebas de teclado/foco, móvil, 320 px y texto al 200%. No equivale a conformidad WCAG completa. Se preserva advertencia sin JavaScript; aceptar la dependencia del transporte privado sigue pendiente. [Lista humana](reports/F1.3/manual-accessibility-checklist.md).

## 42. Pruebas históricas

**229/229 PASS:** 181 Python, 17 Node y 31 Playwright (21 públicas, seis catálogo, cuatro identidad). Comparación exacta de IDs pytest: cero ausencias. No se cuentan ejecuciones repetidas como pruebas nuevas. Evolución de comité justificada en [arquitectura](docs/40-registry-architecture.md).

## 43. Pruebas nuevas

**99/99 PASS:** 96 Python y tres Playwright. Total final 277 Python + 17 Node + 34 Playwright = **328 únicas**. Casos parametrizados tienen ID completo; los 135 resultados de matriz y capturas son evidencia interna y no se suman otra vez. [Trazabilidad completa](reports/F1.3/validations.json).

## 44. Cobertura de líneas

**95.0693% (5148/5415)**; 267 líneas sin cubrir. Histórico F1.2: 95.8425% (3504/3656); el universo creció. La ejecución final con ramas conserva porcentaje de líneas separado. Exclusiones históricas declarativas/migraciones se mantuvieron; migraciones se prueban directamente en PostgreSQL. Cachés, dependencias y artefactos no se analizan como código propio. [Resumen](reports/F1.3/coverage-summary.json).

## 45. Cobertura de ramas

**83.2521% (1367/1642)**; 275 ramas faltantes y 255 parciales. Cobertura combinada 92.3197%, supera el gate 90%. No había medición histórica de ramas comparable. OBS-025 se mitiga con pruebas significativas de identidad/MFA/correo/sesiones; no se cierra como cobertura total de seguridad.

## 46. Rendimiento

Escenario Windows 11, Python 3.14.3, Django 5.2.20 y PostgreSQL 17.12. Lote inicial: **125.579619 s, 67 230 consultas SQL**; es una limitación de coste (R47), no una certificación de capacidad. La repetición idempotente es otra carga. Medianas de tres rondas detalladas:

| Operación | Segundos | Consultas SQL |
|---|---:|---:|
| template_offices | 0.148753 | 32 |
| template_persons | 0.293012 | 49 |
| dry_run_persons | 0.548565 | 55 |
| template_legal_entities | 0.295708 | 45 |
| dry_run_legal_entities | 0.402897 | 51 |
| template_ownership | 0.263825 | 45 |
| dry_run_ownership | 0.577025 | 51 |
| template_representatives | 0.299610 | 45 |
| dry_run_representatives | 0.765089 | 51 |
| template_occupants | 0.256557 | 45 |
| dry_run_occupants | 0.552428 | 51 |
| template_integral | 0.407705 | 70 |
| dry_run_integral | 1.363877 | 85 |
| own_offices | 0.040321 | 12 |
| office_relationships | 0.074534 | 20 |
| permission | 0.014553 | 4 |
| export_integral | 1.323879 | 61 |
| list_persons | 0.026816 | 5 |
| list_ownership | 0.026540 | 5 |
| list_representatives | 0.022075 | 5 |
| list_occupants | 0.026122 | 5 |
| integral_idempotent_apply | 2.141010 | 206 |

[Mediciones originales y agregadas](reports/F1.3/performance.json).

## 47. Memoria

La ronda detallada registra RSS inicial, máximo muestreado cada 10 ms y final; máximo observado **149 172 224 bytes (~142.3 MiB)**. El lote inicial solo midió RSS al terminar: **151 175 168 bytes (~144.2 MiB)**; no se presenta como su pico. El muestreo puede omitir picos breves. No se midió capacidad productiva concurrente.

## 48. Dependencias

**PASS** uv sync --locked, Ruff (156 archivos de formato), mypy (114 fuentes), checks Django/migraciones, 17 pruebas Node, build Astro, inspección de dist, Compose build/up y auditorías Python/npm sin vulnerabilidades reportadas. Lockfiles conservados y sin herramientas globales. Escaneo OCI, Docker efectivo y Ubuntu independiente: NOT RUN. Cinco advertencias deploy HTTP local se mantienen. [Auditoría](reports/F1.3/dependency-audit.json).

## 49. Respaldos

**PASS.** Respaldo previo a migrar y nuevas copias de validación retenidos; ninguna restauración sobre origen. Inventario final: 24 dumps, todos conservados. Dumps, .env, cachés y claves están excluidos de distribución. [Inventario](reports/F1.3/retention-inventory.json).

## 50. Restauraciones

**PASS.** Copia F1.3 en `restore_check_f479a96b622947c0b3951bfd275caa97`: igualdad de datos/esquema, 22 triggers de padrón y cinco de auditoría, grants ordinarios, 15 asignaciones de rol y cinco factores MFA descifrados con la clave separada. Clave distinta rechazada; origen intacto. [Restauración](reports/F1.3/registry-restore.json).

## 51. Retención

Inventario: **41 bases** del proyecto (una original, nueve sintéticas, 24 restauraciones y siete test), 24 dumps y nueve claves. Se conservan dependencias entre evidencia, bases y claves; candidatos de limpieza son solo documentales con NO ACTION. Política definitiva no aprobada, ninguna eliminación ejecutada.

## 52. Custodia

**NOT RUN** transferencia/custodia independiente externa. Se probó dependencia criptográfica de clave separada, pero clave y dumps siguen locales. Recuperación institucional, custodios, ubicación independiente y política de conservación requieren decisión expresa; no se afirma recuperación ante pérdida total de la laptop.

## 53. Matriz de aceptación

Cada criterio conserva ID, estado, comando y evidencia en [validations.json](reports/F1.3/validations.json). Los NOT RUN no se contabilizan como PASS; preparación para F2 y operación real siguen pendientes.

| ID | Criterio | Estado |
|---|---|---|
| F13-REGISTRY-001 | Personas sin cuenta, referencia estable y sin fusión por similitud | PASS |
| F13-LINK-001 | Vínculo explícito conserva UUID y credenciales | PASS |
| F13-LINK-002 | Correo, suspensión y reactivación conservan identidad permanente | PASS |
| F13-LINK-003 | Invitación individual posterior reutiliza el perfil y no nace del lote | PASS |
| F13-LE-001 | Personas morales independientes y formularios autorizados | PASS |
| F13-OWN-001 | Titular físico XOR moral, copropiedad y porcentaje desconocido | PASS |
| F13-OWN-002 | Suma temporal y precisión; errores no persisten negocio | PASS |
| F13-REP-001 | Representación explícita, facultades y ámbito de consultorios | PASS |
| F13-OCC-001 | Ocupación muchos a muchos y propietario ocupante con titularidad suficiente | PASS |
| F13-REL-001 | Correcciones conservan valores previos e historial inmutable | PASS |
| F13-REL-002 | Periodo semiabierto, expiración y conservación de otros orígenes | PASS |
| F13-COM-001 | Rol y nombramiento vigente; conserva otros roles y deniega sin nombramiento | PASS |
| F13-RESAUTH-001 | Colección propia, IDOR y ausencia de divulgación ajena | PASS |
| F13-RESAUTH-002 | Permisos definitivos y autenticación reciente en servidor | PASS |
| F13-RESAUTH-003 | Revocación, expiración, catálogo y permisos se revalidan | PASS |
| F13-PRIV-001 | Sin autoadjudicación, directorio general ni datos de terceros en vista propia | PASS |
| F13-DIR-001 | Preferencias propias privadas y desactivadas por defecto | PASS |
| F13-REWEB-001 | Administración de personas y entidades; formularios y validación | PASS |
| F13-REWEB-002 | Relaciones, comité, historial y cambios individuales explícitos | PASS |
| F13-REWEB-003 | Intercambio web y descarga efectiva de siete modalidades | PASS |
| F13-XLSTPL-001 | Plantillas vacías, instrucciones, catálogos y encabezados literales | PASS |
| F13-XLSREG-001 | Archivos hostiles o incompatibles rechazados antes de negocio | PASS |
| F13-XLSREG-002 | Personas idempotentes, revisión privada y cero cuentas automáticas | PASS |
| F13-XLSREG-003 | Caducidad, alteración y contexto invalidan revisión | PASS |
| F13-XLSREG-004 | Motor histórico de consultorios y validaciones conservadas | PASS |
| F13-XLSINT-001 | Dependencias y aplicación integral idempotente | PASS |
| F13-XLSINT-002 | Fallo posterior a dependencias revierte lote completo y auditoría | PASS |
| F13-XLSINT-003 | Errores semánticos conjuntos no modifican negocio | PASS |
| F13-XLSEXP-001 | Exportación compatible e histórica protegidas y texto seguro | PASS |
| F13-AUD-001 | Fallo de auditoría revierte persona y perfil | PASS |
| F13-AUD-002 | Vinculación institucional, sin PII en metadatos y protección SQL | PASS |
| F13-SEC-001 | Integridad SQL directa, referencias y claves permanentes | PASS |
| F13-SEC-002 | Invitación a cuenta activa requiere contraseña y MFA existentes | PASS |
| F13-SEC-003 | Revocación específica y duración absoluta de sesión | PASS |
| F13-CONC-001 | Trece casos concurrentes F1.3 con conexiones independientes | PASS |
| F13-A11Y-001 | Axe, teclado, foco, reflujo 320 px y texto 200% automatizados | PASS |
| F13-REG-001 | 229 pruebas históricas y 99 nuevas únicas aprobadas | PASS |
| F13-REG-002 | 557 archivos protegidos y 17 consultorios originales intactos | PASS |
| F13-BAK-001 | Respaldo previo y restauración F1.3 aislada con clave separada | PASS |
| F13-OPS-001 | Compose saludable, contenedor ordinario y 50 consultas sin conexiones remanentes | PASS |
| F13-OPS-002 | Servicios del proyecto detenidos, volúmenes y máquina compartida conservados | PASS |
| F13-OPS-003 | Demostración aislada, 400 personas, 30 entidades, 250 consultorios nuevos | PASS |
| F13-OPS-004 | Inventario de retención sin eliminación | PASS |
| F13-SEC-004 | Auditorías de dependencias Python/npm sin hallazgos reportados | PASS |
| F13-REG-003 | Cobertura de líneas >=90%; ramas separadas | PASS |
| F13-OPS-CHECK-migration-apply | Comando de calidad: migration-apply | PASS |
| F13-OPS-CHECK-runtime-grants | Comando de calidad: runtime-grants | PASS |
| F13-OPS-CHECK-uv-locked | Comando de calidad: uv-locked | PASS |
| F13-OPS-CHECK-ruff | Comando de calidad: ruff | PASS |
| F13-OPS-CHECK-format | Comando de calidad: format | PASS |
| F13-OPS-CHECK-mypy | Comando de calidad: mypy | PASS |
| F13-OPS-CHECK-django-check | Comando de calidad: django-check | PASS |
| F13-OPS-CHECK-migration-drift | Comando de calidad: migration-drift | PASS |
| F13-OPS-CHECK-migration-state | Comando de calidad: migration-state | PASS |
| F13-OPS-CHECK-django-deploy-local | Comando de calidad: django-deploy-local | PASS |
| F13-OPS-CHECK-node-tests | Comando de calidad: node-tests | PASS |
| F13-OPS-CHECK-astro-build | Comando de calidad: astro-build | PASS |
| F13-OPS-CHECK-static-artifacts | Comando de calidad: static-artifacts | PASS |
| F13-OPS-CHECK-compose-build | Comando de calidad: compose-build | PASS |
| F13-OPS-CHECK-compose-up | Comando de calidad: compose-up | PASS |
| F13-A11Y-MAN-001 | Recorrido completo con teclado físico: formularios, tablas, diálogos y descargas | NOT RUN |
| F13-A11Y-MAN-002 | Lector de pantalla: personas sin cuenta, copropiedad, facultades, errores y resultados | NOT RUN |
| F13-A11Y-MAN-003 | Foco visible y orden lógico con tecnología de apoyo | NOT RUN |
| F13-A11Y-MAN-004 | Contraste numérico de todos los estados, temas y alto contraste del sistema | NOT RUN |
| F13-A11Y-MAN-005 | Dispositivo táctil real: objetivos, gestos y formulario de representantes amplio | NOT RUN |
| F13-A11Y-MAN-006 | Zoom/reflujo y ampliación de texto con navegador y pantalla reales | NOT RUN |
| F13-A11Y-MAN-007 | Comprensión de vigencia, porcentaje desconocido, cancelación y revocación | NOT RUN |
| F13-A11Y-MAN-008 | Errores asociados, resumen y recuperación del formulario sin pérdida de contexto | NOT RUN |
| F13-A11Y-MAN-009 | Comprensión de simulación, cambios, atomicidad y confirmación de Excel | NOT RUN |
| F13-A11Y-MAN-010 | Facilidad de lectura/edición de las siete plantillas con tecnología de apoyo | NOT RUN |
| F13-A11Y-MAN-011 | Preferencias de privacidad y ausencia de publicación automática comprensibles | NOT RUN |
| F13-A11Y-MAN-012 | Mensajes sin JavaScript y aceptación de la dependencia del transporte privado | NOT RUN |
| F13-SEC-PROD-001 | HTTPS, HSTS, cookies seguras y DEBUG desactivado en entorno productivo | NOT RUN |
| F13-SEC-PROD-002 | Escaneo OCI de imágenes | NOT RUN |
| F13-OPS-DOCKER | Ejecución efectiva con Docker | NOT RUN |
| F13-OPS-UBUNTU | Ejecución en Ubuntu independiente | NOT RUN |
| F13-BAK-CUSTODY | Custodia externa independiente de dumps y clave MFA | NOT RUN |
| F13-OPS-RETENTION | Política institucional de retención y limpieza aprobada | NOT RUN |
| F13-PRIV-PROD | Aviso de privacidad y operación real aprobados | NOT RUN |
| F13-OPS-CAPACITY | Capacidad sostenible y concurrencia productiva | NOT RUN |
| F13-OPS-F2 | Aceptación de F1.3 y autorización explícita para iniciar F2 | NOT RUN |
| F13-OPS-REAL-MAIL | Envío de correos reales dentro de F1.3 | NOT APPLICABLE |

## 54. Riesgos

Se preservaron R01–R35 y se añadieron R36–R47 en [registro](docs/14-risk-register.md): duplicidad/vínculo, titularidad y porcentajes, facultades excesivas, revocación, importación/referencias, datos privados, parser, respaldo/custodia, accesibilidad y coste de lotes. Las pruebas son mitigación, no cierre automático. Permanecen OBS-025 (ramas sensibles restantes) y OBS-026 (dependencia JavaScript).

## 55. Desviaciones

Se corrigieron agotamiento de conexiones/imagen antigua, guard de migración nueva, expectativa de comité, preparación sintética interrumpida, nombres de evidencias iniciales, colisión DOM action, reflujo y preparación de sesión expirada. Los límites de autenticación y controles SQL no se desactivaron. Se normalizó LF en cuatro migraciones nuevas con AST idéntico mediante commit adicional. [Desviaciones y evidencia](reports/F1.3/deviations.json).

## 56. Bloqueos

No hay bloqueo técnico pendiente para revisar el candidato local. Revisión humana F1.3, custodia externa, retención, HTTPS/privacidad/correo productivos, OCI, Docker, Ubuntu y capacidad real están NOT RUN, con riesgos explícitos. No se inventó aprobación ni se marcaron estas preparaciones como validaciones ejecutadas.

## 57. Hash candidato

**Candidato funcional F1.3: `d484286d28a55fb18e37011e46628ef32885b5e0`.** Implementación en `d9c55a07c8fe30d2470f694ea96d4f0af3782622` y normalización semánticamente neutra de migraciones nuevas en el candidato. El cierre documental se registra después en commit separado; para conocerlo usar `git log -1 --format="%H %s" -- results-F1.3.md`. No se escribe el hash del commit dentro de sí mismo.

## 58. Estado Git

Commits locales sin reescribir historial ni publicar. Diff completo revisado respecto de baseline-f1.2; migraciones anteriores/archivos protegidos y secretos conocidos comprobados. El único archivo previo ajeno a esta entrega que debe seguir no rastreado es `reports/F1.2/runs/20261206T215116Z-376ccfb5/synthetic-demo.json`. No se crea baseline-f1.3. El manifiesto de candidato enumera cambios y migraciones.

## 59. Estado de servicios

**Detenidos** db, backend y public de este proyecto; puertos 55432, 8000, 8001 y 4321 sin escucha al cierre. Volúmenes postgres-data e identity-private conservados. La máquina Podman compartida permanece disponible; no se detuvieron otros proyectos. [Verificación](reports/F1.3/operations-close.json).

## 60. Instrucciones de reproducción

Consultar [guía local completa](docs/43-local-registry-operations.md) y [procedimiento Excel](docs/41-registry-excel.md).

```powershell
# Desde la raíz del repositorio, solo si la máquina existente está detenida:
podman machine start astrogatolabs
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python scripts/compose.py up -d --no-build
# Portal: http://127.0.0.1:8000/portal/login/
```

Demostración nueva aislada (sin cargar ejemplos en origen):

```powershell
$env:PORTAL_ORIGIN = 'http://127.0.0.1:8001'
uv run python tests/prepare_registry_demo.py
$env:ASTRONEXUS_DEMO_REFERENCE = '.cache/f13-active-demo.json'
uv run python tests/run_identity_demo.py
# http://127.0.0.1:8001/portal/login/
```

Desde Padrón → Importaciones y exportaciones, seleccionar modalidad y torre cuando corresponda, descargar plantilla vacía, cargar/simular y revisar errores/diferencias antes de confirmar. Integral resuelve personas y relaciones juntas. Las credenciales sintéticas permanecen en el mecanismo privado local y no se imprimen en este informe.

Probar varios consultorios con owner/doctor sintético en Mis consultorios. Para revocación, terminar una representación con motivo como administrador y volver a consultar como representante: se retira ese origen, conservando otros vigentes. Para detener: Ctrl+C en la demostración y `uv run python scripts/compose.py stop`. No borrar bases ni volúmenes. Las suites y variables exactas están en la guía y validations.json.

## 61. Preparación para F2

**NOT RUN: F2 no iniciada ni autorizada.** F1.3 queda lista para revisión local del responsable, con estado WARNING y reservas explícitas. No hay publicación/despliegue remoto, directorio operativo general, servicios de IA, correos reales ni usuarios reales nuevos. La etiqueta baseline-f1.3 requiere aceptación expresa posterior.
