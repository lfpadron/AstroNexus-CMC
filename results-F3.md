# AstroNexus CMC — resultados F3A–F3G

Fecha de cierre documental: 07/12/2026 23:25 (America/Mexico_City). Producto de Astrogato Labs. Este sistema no es un expediente clínico.

## 1. Resumen ejecutivo

Candidato local F3A–F3G implementado para revisión: **WARNING**, con 729 pruebas únicas aprobadas (468 históricas y 261 nuevas). No hay aceptación humana F3 ni preparación productiva. Motor antimalware real y escaneo OCI permanecen bloqueados; los archivos ajenos a la lista sintética no se autorizan. [Matriz completa](reports/F3/validations.json).

## 2. Estado inicial

Árbol inicialmente limpio en `a9f8fe79f9dd85028ddaa72dda294b9856fce7b9`. Ese commit del responsable agregó dos evidencias históricas legítimas. Se inventariaron 1,650 archivos protegidos, 48 migraciones, 53 bases, 28 dumps y 15 claves antes de intervenir. [Inspección inicial](reports/F3/initial-inspection.json).

## 3. Baseline-f2

Tag anotado `baseline-f2` sobre el cierre aceptado `43411a89513227966fd8788e5e8480356d3dc084`; candidato funcional F2 `73890ddf179149daf5601c74711fc6d9635ad2d0`. Las referencias previas permanecen intactas. No se creó baseline-f3. [Manifiesto](reports/F3/baseline-manifest.json).

## 4. Aceptación humana F2

Once criterios PASS reportados por el responsable; F2-A11Y-MAN-007/009/010/012 siguen NOT RUN. No se inventaron fecha, dispositivo, lector de pantalla ni observaciones faltantes. La aceptación F2 no se transfiere a F3. [Registro separado](reports/F3/f2-acceptance-and-accessibility.json).

## 5. Decisiones ratificadas

DEC-001–062 conservadas; DEC-048–062 rigen documentos. No se modificaron límites administrativos 4/3, contraseña 12–20 ASCII, separación de identidad/roles/relaciones ni exclusión de expedientes clínicos. [Decisiones](docs/17-decision-register.md).

## 6. Interpretaciones técnicas

ADR-023–027 documentan publicación exacta e inmutable, audiencia actual, escaneo sobre bytes exactos, confirmación explícita y búsqueda/exportación autorizadas. Son interpretaciones de implementación; no nuevas decisiones institucionales. [ADR-023](docs/adr/023-immutable-document-publication.md), [ADR-024](docs/adr/024-live-document-audiences.md), [ADR-025](docs/adr/025-exact-byte-scan-and-retention.md), [ADR-026](docs/adr/026-explicit-reading-and-snapshots.md), [ADR-027](docs/adr/027-authorized-search-and-export.md).

## 7. Arquitectura

Monolito modular Django 5.2/Python 3.14 con `documents` y `file_security`, PostgreSQL real y sitio Astro independiente. La imagen backend incluye el módulo compartido de informes. No se agregaron servicios de fases futuras. [Arquitectura](docs/56-document-architecture.md).

## 8. Modelo de dominio

Documento, versión, categoría/política, revisión, aprobación, archivo/verificación, audiencia, destinatario original/posterior, consulta, confirmación y fotografía inmobiliaria son entidades separadas. UUID y folio permanecen. [Modelo](docs/57-document-domain.md).

## 9. Categorías y políticas

Política versionada por categoría: formatos, tamaño, modalidad, aprobación/separación, seguimiento, historia, extracción, dimensiones y roles permitidos. Un cambio no reescribe versiones publicadas y exige revalidación para publicar revisiones anteriores. [Políticas](docs/59-document-category-policy.md).

## 10. Borradores

Cada edición agrega revisión y usa número esperado para detectar cambios concurrentes. La interfaz restringe gestión, selección de archivos, vista previa y descarte. Los archivos rechazados se conservan fuera de la publicación. [Ciclo](docs/58-document-lifecycle.md).

## 11. Aprobaciones

La aprobación identifica revisión, política y conjunto exacto de archivos. Edición, cambio de política o pérdida de facultad impiden reutilizarla. La separación de actores se exige según categoría. Se probó consulta privada del PDF y aprobación desde navegador.

## 12. Publicación

Transición, creación de versión, snapshots, consumo de temporales y auditoría son atómicos. La programación es un comando manual acotado, idempotente y sin tarea persistente. La demo programada sigue futura; ejecutar el comando con cero vencidos no se presenta como publicación real de ese ejemplo. Los casos automáticos ejercitan fechas vencidas y ejecutores concurrentes. [Validación](reports/F3/document-lifecycle-validation.json).

## 13. Versiones

Las versiones publicadas, archivos seleccionados, fechas y relación con la versión previa quedan protegidos por triggers SQL. No se reutiliza un temporal consumido ni se regresa automáticamente a una versión sustituida o revocada. [Validación](reports/F3/document-version-validation.json).

## 14. Vigencias

Timestamps UTC y presentación Ciudad de México. Inicio incluido, fin excluido. Una publicación futura no sustituye todavía la vigente; al vencer o revocarse la actual no reaparece una anterior. Las fechas publicadas coinciden exactamente con lo aprobado.

## 15. Periodos

Mes, trimestre, año y rango pertenecen al documento y se separan de publicación/vigencia. La demo incluye octubre, noviembre y diciembre de 2026, corrección de noviembre y anexo XLSX de diciembre. [Periodos](docs/62-document-periods.md).

## 16. Audiencias

Unión entre grupos e intersección de dimensiones dentro de cada grupo y consultorio: institución, campus, torre, piso, consultorio, roles, propietario, ocupante, representante y comité. Se consultan relaciones vigentes antes de conteos, búsqueda, paginación y contenido. [Validación](reports/F3/audience-validation.json).

## 17. Autorización

Permiso efectivo, ámbito, rol permitido por categoría y audiencia actual se verifican en servidor. La revocación no puede tomar el ámbito amplio de otro rol para evadir la categoría. El administrador técnico recibe 403; administrar cuentas no concede negocio. [Matriz HTTP y PostgreSQL](reports/F3/permission-matrix.json).

## 18. Representación

Facultad DOCUMENT_VIEW explícita, vigencia y ámbito inmobiliario. Consulta y confirmación pertenecen a la persona física actuante; no se acreditan automáticamente al representado. La demo `multiple` incluye entrega, confirmación y fotografías de sus asociaciones.

## 19. Revocación

Evento conservado con motivo; impide acceso ordinario y no recupera la versión anterior. La historia requiere facultad, política y audiencia actuales; sigue sujeta a restricción excepcional.

## 20. Restricción

Medida excepcional conserva versión, archivos, lectura y auditoría. Prevalece sobre consulta ordinaria e histórica, incluidos enlaces previos. No se habilitó un camino de recuperación privilegiado sin contrato y pruebas.

## 21. Almacenamiento privado

Original cifrado fuera de raíces públicas; hash y tamaño exactos, límites de 25 MiB/archivo, cinco archivos y 100 MiB por revisión. Temporales vencidos dejan de seleccionarse sin borrado físico. Reconciliación informa ausencias/corrupción y no repara ni elimina. [Almacenamiento](docs/64-document-private-storage.md).

## 22. Antimalware

ClamAV OCI fijado por digest, usuario sin privilegios, red interna y sin puerto publicado. Actualización manual separada; límite de memoria y guardián de recursos. Adaptador compartido con tickets. [Validación y límites](reports/F3/antimalware-validation.json).

## 23. Estado y antigüedad de firmas

Motor y firmas efectivos no disponibles. No hay fecha de firmas reales validada ni tiempo de actualización medido. El límite configurado es 48 horas, acotable hasta 72; ausencia, obsolescencia, cambio de generación, error y timeout deniegan autorización. El equipo no cumplió el margen de 4 GiB disponibles para iniciar/actualizar.

## 24. Pruebas contra motor real

BLOCKED: PDF/XLSX limpios, muestra inocua EICAR, obsolescencia efectiva, fallo/recuperación y escaneo real F2. Cero PASS contra motor real. Pruebas de transporte controlado, validación estructural e imagen descargada no sustituyen este gate; F2-PROD-004 continúa abierto.

## 25. Integración con F2

Verificación del original y derivado de evidencias de tickets, observaciones conservadas aun al fallar después y comprobación exacta al publicar. No hubo reescaneo ni migración sobre la demo F2 aceptada. Los siete recorridos históricos de tickets pasaron en una copia sintética nueva de 500 tickets.

## 26. Cuarentena

Archivos no aceptados permanecen privados y fuera de selecciones publicables. Las observaciones del escáner son de solo adición, con diagnóstico acotado; no se imprimen bytes, nombres arbitrarios del motor ni secretos. [Seguridad de archivos](reports/F3/attachment-security.json).

## 27. Control de consultas

GET de ficha no registra lectura. POST autorizado inicia la entrega y genera el hecho cuando hay seguimiento. La interfaz distingue consulta, descarga y confirmación; no afirma que recibir bytes demuestre comprensión.

## 28. Descargas

Revalidación de sesión/audiencia y hash antes de entregar, sin rutas públicas. Respuestas privadas sin caché. Compose verificó el hash del PDF descargado vía HTTP por el propietario y la denegación del rol técnico.

## 29. Confirmaciones

Acción expresa no preseleccionada, entrega previa de la misma versión y persona, unicidad e idempotencia. Una versión nueva vuelve a requerir confirmación; no hay confirmación por abrir o descargar. [Trazabilidad](reports/F3/reading-traceability-validation.json).

## 30. Fotografías inmobiliarias

Cada hecho conserva asociaciones activas al ocurrir: consultorio/código, torre, piso, relación, representado y si esa relación concedió acceso. Cambios posteriores no reescriben la fotografía.

## 31. Nuevos integrantes

La audiencia vigente genera pendientes actuales sin heredar confirmaciones. La demo agrega y termina únicamente una titularidad sintética F3; conserva la confirmación del titular anterior y deja al nuevo titular pendiente.

## 32. Indicadores

Destinatarios originales, actuales y posteriores, personas sin cuenta, consultas, descargas, confirmaciones actuales/históricas y pendientes se separan. El denominador excluye personas sin cuenta y solo aplica a versiones vigentes que piden confirmación. No se infiere lectura por consultorio.

## 33. Exportación Excel

Cinco hojas, filtros acotados, fechas locales tipadas más UTC, texto literal sin fórmulas, paneles inmovilizados y filtros. Límites: 500 versiones, 50,000 filas combinadas, 25 MiB y 30 s; conteos previos impiden cargar un reporte excesivo. Reautorización final y auditoría de filtros normalizados. Dos ejemplos poblados y sus 20 vistas se revisaron sin alterar los XLSX. [Nominal](outputs/F3/runs/20261208T045354Z-fb5f27dc/demo/lectura-nominal.xlsx), [agregado](outputs/F3/runs/20261208T045354Z-fb5f27dc/demo/lectura-agregada.xlsx), [contrato](docs/66-document-excel.md).

## 34. Búsqueda

Metadatos y texto PDF extraíble con PostgreSQL/índice GIN español; autorización antes de coincidencias y conteos. Extracción acotada en proceso separado, sin OCR ni IA. Siete PDF sintéticos incluidos con hashes; el documento sin texto se identifica sin inventar extracción. [Validación](reports/F3/search-validation.json).

## 35. Portal

Lista, búsqueda, pendientes, ficha, historia, periodos, métricas, Excel, borradores, audiencia, carga, rechazo, aprobación, programación, categorías y restricciones. Ocho pruebas documentales de navegador y 64 capturas/axe. [Capturas](reports/F3/screenshots-manifest.json).

## 36. API

REST privada `/api/v1/documents/`, sesión/CSRF y permisos definitivos probados. Campos y tipos cerrados, paginación acotada, respuestas sin caché y mismas autorizaciones que el portal. Sin registro público ni API F4. [Contrato](docs/67-document-api.md).

## 37. AstroTrace

Mutaciones y hechos auditados con identificadores, actor real, institución, correlación, hashes y filtros acotados. La auditoría no almacena texto de documentos ni secretos. La verificación fallida conserva su hecho aunque falle posteriormente el archivo.

## 38. Seguridad PostgreSQL

Restricciones de pertenencia/contexto, inmutabilidad, inserción exacta, unicidad y auditoría probadas directamente. Rol operativo no superusuario y sin UPDATE/DELETE/TRUNCATE sobre hechos inmutables; permisos mínimos diferenciados para borradores/índice. Migraciones originales preservadas. No se afirma inviolabilidad frente al operador privilegiado.

## 39. Accesibilidad automática

Axe sin violaciones detectadas en las vistas documentales capturadas, teclado/salto/foco, 320 CSS px, texto al 200%, movimiento reducido y colores forzados. Revisión visual del agente separada. No equivale a certificación WCAG ni a lector de pantalla humano.

## 40. Accesibilidad humana pendiente

Los 18 criterios F3 permanecen NOT RUN con responsable, dispositivo, fecha y observación por completar. [Lista manual](reports/F3/manual-accessibility-checklist.md). No se trasladaron PASS humanos de F2.

## 41. Pruebas históricas

468 IDs históricos preservados y repetidos: 410 Python, 17 Node y 41 Playwright. Los dos recorridos que requieren PostgreSQL apagado se repitieron al cierre con esa condición. Sus primeros fallos de precondición se conservaron; no se debilitaron aserciones.

## 42. Pruebas nuevas

261 pruebas únicas nuevas, parametrizaciones identificadas y reintentos adjuntos sin duplicar conteos. Todos los casos ejecutados de la matriz final son PASS. Las reservas no ejecutadas aparecen por separado y no se cuentan como pruebas aprobadas.

## 43. Cobertura de líneas

93.55%: 9164 líneas cubiertas de 9796. Fuente: ejecución acumulativa final PostgreSQL. [Resumen por módulo](reports/F3/coverage-summary.json).

## 44. Cobertura de ramas

80.66%: 2402 salidas de rama cubiertas de 2978. Las ramas críticas se complementan con SQL directo y concurrencia; no se declara cobertura exhaustiva.

## 45. Cobertura combinada

90.54% frente al umbral ≥90%. Se mantuvieron exclusiones históricas declarativas/migraciones/arranque; ninguna exclusión F3 se añadió para aprobar. Dependencias, cachés y artefactos no son código propio. La ejecución previa 89.57% se conserva como intento insuficiente.

## 46. Concurrencia

48 carreras F3: 24 escenarios en ambos órdenes, con dos sesiones PostgreSQL distintas y bloqueo observado. Incluyen versiones, aprobación/roles, programación, descarga/revocación/restricción, doble confirmación, relaciones, suspensión, Excel, temporales, archivos cambiados, fallo de auditoría y búsqueda. [Resultados](reports/F3/concurrency-results.json).

## 47. Rendimiento

Estado observado **PASS**; población final: 252 consultorios, 401 personas, 300 cuentas, 302 documentos, 602 versiones, 29992 consultas/descargas y 14 confirmaciones. Rondas, SQL, mediana/máximo y recursos en [medición](reports/F3/performance.json). Los eventos en lote son fixtures, no 30,000 solicitudes HTTP. El Excel medido se limita a una versión/persona y mantiene el límite del reporte completo.

## 48. Memoria

Se conservan las interrupciones de carga por el margen de 512 MiB; no se redujo el guardián. Se retomó la misma copia después de liberar servicios. El escenario ampliado opcional quedó NOT RUN. RSS muestreado, memoria disponible, disco y estadísticas de PostgreSQL están en el informe; no se certifica capacidad productiva.

## 49. Dependencias

`uv sync --locked`, Ruff, formato, mypy, checks Django/migraciones, Node y Astro pasaron. pip-audit y npm audit no reportaron vulnerabilidades conocidas en las versiones instaladas al ejecutar; no es garantía futura. Python y npm conservan lockfiles, sin herramientas globales nuevas.

## 50. Escaneo OCI

Imágenes backend y sitio construidas y ejecutadas localmente sin privilegios, raíz de solo lectura y usuario 10001; digest del motor fijado. HTTP, autenticación/MFA, autorización y PDF exacto pasaron. El escaneo de vulnerabilidades OCI sigue BLOCKED por falta de escáner y margen seguro; no se confunde con pip-audit ni con antimalware. Docker y host Ubuntu independiente no validados.

## 51. Respaldos

Backup antes de F3 y backups adicionales de la demo, retenidos con sus informes. Incluyen base/esquema y paquetes privados con claves separadas del material distribuido. No se sobrescribieron dumps previos.

## 52. Restauración

PASS: destino exacto `restore_check_d2e89bb9307e43c6ab7781fe490594ba` y copia funcional `f3_demo_restore_a9c600b2591b40ebad4c54ee60489a82` conservados. Tablas/esquema/permisos, hashes privados y claves iguales; MFA/login, clave incorrecta rechazada, PDF, lectura idempotente, historia/denegación, búsqueda, Excel y evidencias de tickets funcionaron. [Informe](reports/F3/restore-validation.json).

## 53. Custodia

NOT RUN para almacenamiento independiente, pérdida total del equipo y recuperación externa. Copias en esta laptop no constituyen custodia independiente. La clave sigue fuera de Git y los entregables.

## 54. Retención

78 bases, 34 dumps, 31 claves y 2864 archivos privados inventariados. Cero borrados autorizados o ejecutados. [Inventario](reports/F3/retention-inventory.json).

## 55. Preservación histórica

**PASS**: 1,650 archivos históricos, 48 migraciones, dumps/claves originales y tags conservados; filas históricas y esquema del origen, y tablas/archivos de la demo F2 aceptada sin cambios. Se añadieron tres hechos foundation.checked de las pruebas históricas de infraestructura; se comprobó por hash que las 56 auditorías originales permanecen intactas. Persisten los 17 consultorios originales y 0 usuarios originales. [Comprobación](reports/F3/integrity-check.json).

## 56. Matriz de aceptación

[validations.json](reports/F3/validations.json) conserva criterio/ID, comando, esperado, observado, estado, evidencia e intentos. Preparación, revisión documental y simulación no se presentan como ejecución real. La aceptación humana F3 y el tag baseline-f3 requieren decisión expresa posterior.

## 57. Riesgos

R69–R92 incluyen antimalware, recursos, parser, vigencias, audiencias, firma/representación, búsqueda, Excel, privacidad, roles, custodia y límites de pruebas. [Registro](docs/14-risk-register.md). Persisten riesgos previos y no se declara preparación productiva.

## 58. Desviaciones

Los fallos de implementación detectados se corrigieron y repitieron: triggers de contexto/fechas, límites de parsing, exportación, combinación de roles y arranque CLI. Preparaciones fallidas, pruebas con base reutilizada, déficit de cobertura, guardias de memoria y precondiciones de servidor apagado permanecen conservados. Las pruebas reales del motor y el escenario ampliado no se ejecutaron.

## 59. Bloqueos

Antimalware real/firmas/muestra inocua, escaneo OCI, Docker independiente, revisión humana, custodia externa y capacidad ampliada siguen abiertos. Los controles fallan cerrados; ninguna reserva autoriza archivos reales, publicación ni eliminación de evidencia.

## 60. Hash candidato

Commit funcional candidato: `4b4b8265d9b95231ebe8d09699baf2514d7c0c4d`. El cierre documental se realiza en un commit posterior separado; no se intenta incluir el hash del commit dentro de sí mismo. No se hizo push ni se creó baseline-f3.

## 61. Estado Git

Cambios funcionales revisados respecto de baseline-f2, secretos comprobados en staging y trabajo legítimo preservado. Este informe y las evidencias consolidadas pertenecen al commit documental posterior. El estado final se verifica después de ese commit y se registra en un recibo local excluido de Git, evitando autorreferencia.

## 62. Estado de servicios

Cierre operativo **PASS**: servicios de AstroNexus CMC detenidos; bases, volúmenes, claves, respaldos y privados conservados. Máquina compartida Podman no detenida. [Comprobación de contenedores y puertos](reports/F3/operations-close.json).

## 63. Instrucciones de reproducción

[Guía PowerShell completa](docs/68-local-document-operations.md): comprobar/iniciar máquina solo si está detenida, uv, PostgreSQL, antimalware guardado por recursos, preparación aislada, portal 8001, credenciales sintéticas privadas, escenarios, programación manual, búsqueda, reconciliación y cierre. Usar `uv run python -m scripts.antimalware` para el CLI del motor. La aprobación del ejemplo es de un solo uso; preparar nueva copia para repetir todo el recorrido.

## 64. Preparación para F4

Únicamente contrato documental de consulta autorizada con actor actual, UUID de versión y hash exactos. [Contratos](docs/12-integration-contracts.md). No se inició F4, IA, calendario, campañas, carrusel, correo externo, notificaciones, S3, Redis o tareas persistentes. Se entrega para revisión y autorización expresa del responsable.
