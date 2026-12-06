# AstroNexus CMC — resultados F1.2A–E

Producto de Astrogato Labs. Entrega del 6 de diciembre de 2026, America/Mexico_City; evidencia técnica con marcas UTC. **Lista para revisión local**, sin aceptación humana F1.2 ni autorización de operación real. F1.3 no iniciada.

## 1. Resumen ejecutivo

Identidad, autenticación, MFA, autorización, sesiones, administración temporal, portal privado y catálogo web implementados y probados con PostgreSQL real. **229 pruebas únicas PASS: 140 anteriores y 89 nuevas. Cero fallas en las ejecuciones finales seleccionadas. Cobertura Python: 95.84%.** Fallos intermedios conservados.

La [matriz acumulativa](reports/F1.2/validations.json) contiene 60 criterios: 53 PASS, cuatro NOT RUN, dos BLOCKED y uno NOT APPLICABLE. Los criterios críticos ejecutados son PASS. Operación real BLOCKED; publicación fuera del alcance autorizado.

## 2. Estado inicial

Se preservó ee24db6034cf04549e0971d00e0d5adfaf9f66cd, con el lanzador LAN y las plantillas/carga de 17 oficinas del responsable. DEC-017–024 documentadas en 3d57117; pausa en 0aff52b. Reanudación con directorio limpio. [Inspección inicial](reports/F1.2/initial-inspection.json) e [inventario inicial de base](reports/F1.2/database-initial-inspection.json).

## 3. Baseline-f1.1

Etiqueta anotada local sobre **ddc6b7d52006b95cd0b31be14a7f2a654ee86aaa**; objeto de etiqueta 52fa7392c8a1d14f2e504334ba53e64b4cb2c3d8. Candidato funcional F1.1: 9b8f295c0f2cd398f8f670c6da26fff946ce6cab. Aceptación con reservas conservada. No se creó baseline-f1.2.

## 4. Integridad histórica

PASS: 175 archivos protegidos, 11 migraciones anteriores y 12 dumps iniciales conservan hash. Las 13 bases iniciales siguen presentes. Las cinco tablas del catálogo original conservan conteos y hashes: **17 oficinas y cero usuarios** en la base original. [Integridad](reports/F1.2/integrity-check.json). Cada repetición conserva evidencia en una carpeta única.

## 5. Aceptación humana F1.1

Seis criterios RE-MAN-A11Y-001–006 PASS **reportados por el responsable** en el mandato; no ejecutados por el agente. Fecha, navegador, dispositivo, lector y mediciones siguen sin proporcionarse. El informe anterior no se alteró; [ratificación separada](reports/F1.2/f11-acceptance-and-accessibility.json). No se transfieren esos PASS a F1.2.

## 6. Ratificación DEC-017 a DEC-024

Conservadas en [registro](docs/17-decision-register.md) y [política](docs/31-identity-policy-and-interpretations.md). Contraseña 12–20 ASCII, invitaciones, MFA administrativo, vigencias, máximo cuatro nombramientos/tres habilitados y separación de identidad de relaciones institucionales. Sin reinterpretar titularidad u ocupación como roles.

## 7. Interpretaciones técnicas adicionales

[ADR 010](docs/adr/010-institutional-identity-and-server-authorization.md), [011](docs/adr/011-temporal-coverage-and-append-only-history.md) y [012](docs/adr/012-private-receipts-and-sensitive-form-transport.md): autoridad del servidor, intervalos semiabiertos, bloqueos y recibos privados. Son decisiones de implementación.

Los POST usan fetch del mismo origen para conservar no-referrer y CSRF. El navegador verificó Origin y ausencia de Referer; no se acepta Origin null ni se desactiva CSRF. Se requiere JavaScript, anunciado mediante noscript; no se añadió HTMX.

## 8. Modelo de identidad

UUID permanente, correo principal, estado y versión de autenticación separados. Perfil personal y hasta cuatro contactos adicionales informativos; estos no autentican ni recuperan cuentas. Historial por inactivación. IDN-001 PASS. [Arquitectura](docs/32-identity-architecture.md).

## 9. Membresías

InstitutionMembership liga persona e institución con vigencias. Cuenta, correo verificado, institución, membresía y sesión se comprueban en servidor; revocación inmediata. MEM-001 y RBAC-002 PASS.

## 10. Roles y permisos

Siete roles, concesiones explícitas y ámbitos institucional/edificio/área; denegación predeterminada. SYSTEM_ADMIN requiere nombramiento, habilitación y MFA para administrar. No concede módulos futuros. La [matriz](reports/F1.2/permission-matrix.json) distingue configuración de escenarios ejecutados; no afirma prueba exhaustiva de cada combinación posible.

## 11. Empresas y áreas

Company, ServiceArea, StaffAssignment, especialidades y perfil profesional disponibles mediante operaciones autorizadas. Médico exige especialidad principal; propietario no médico no. ORG-001 PASS. Sin representación legal, titularidad o acceso físico.

## 12. Invitaciones

Tokens aleatorios de 256 bits, solo resumen criptográfico en base, 72 horas y consumo único. Reenvío revoca enlace anterior. Captura local cifrada después del commit; destinatarios reales rechazados. INV-001–003 y AUTH-002 PASS. Ningún correo real enviado.

## 13. Activación

GET no consume; POST con CSRF valida token, contraseña y perfil. Administración exige MFA antes de ejercer permisos. Sin registro público, autenticación provisional ni panel Django para usuarios finales. Servicio y navegador PASS.

## 14. Contraseñas

DEC-017: 12–20 ASCII, mayúscula/minúscula/dígito, cero a dos signos; rechazo de espacios, controles, secuencias de cuatro y componentes de identidad. Casos límite parametrizados; pegar y mostrar/ocultar disponibles. PWD-001 PASS. Se conserva el riesgo de una política restrictiva.

## 15. Argon2id

Hash efectivo con time_cost 2, memory_cost 102400 KiB y parallelism 8. Verificadores anteriores compatibles conservados. Mediana local de hash 90.052 ms y verificación 84.434 ms, tres muestras cada una; no certifica capacidad.

## 16. Autenticación

Correo principal normalizado, contraseña, estado de cuenta, membresía, MFA correspondiente y sesión definitiva. Contactos adicionales no permiten entrar; mensajes genéricos. AUTH-001 PASS. Credenciales sintéticas aleatorias privadas fuera de Git.

## 17. Limitación de intentos

Limitador persistente por claves resumidas de cuenta/origen, con fallos repetidos y rechazo probados. Sin Redis ni servicio externo. AUTH-001 PASS; no sustituye controles de infraestructura productiva.

## 18. MFA

TOTP cifrado mediante clave separada de PostgreSQL; ventana ±1 y contador contra repetición. Alta comprueba propietario y caducidad; QR inválido/vencido produce error controlado. MFA-001–002 y carrera TOTP PASS. Capturas sin secretos ni QR.

## 19. Códigos de recuperación

Diez códigos resumidos y de un solo uso. Recuperación restringida al reemplazo de factor; conserva el anterior hasta confirmar el nuevo para evitar huecos administrativos. Regenerar revoca sesiones. REC-001 y REC-003 PASS.

## 20. Recuperación de contraseña

Enlace local de 30 minutos, un solo uso y protección concurrente. Restablecer revoca sesiones y conserva MFA. Respuesta genérica y captura cifrada. REC-002 PASS.

## 21. Cambio de correo

Reautenticación, verificación del nuevo, notificación al anterior y revocación de sesiones. Conserva UUID y relaciones. EMAIL-001 PASS.

## 22. Sesiones

Administrativas: 30 minutos inactivas/ocho horas absolutas. Ordinarias: dos/24 horas. Reautenticación reciente: cinco minutos. Rotación tras login, MFA y reautenticación; aviso previo a expiración. Polling/estáticos no prolongan actividad. SES-001/003 PASS; percepción humana del aviso pendiente.

## 23. Revocación

Cuenta, roles, membresías, factores y sesiones se revalidan; la versión de credenciales rechaza sesiones anteriores. Escrituras sensibles repiten autorización dentro de bloqueos. SES-002, RBAC-001 y carrera contra escritura PASS.

## 24. Nombramientos

Máximo cuatro personas nombradas por institución, vigencia e historial protegidos. Contadores distinguen nombradas, habilitaciones programadas y administradores efectivos, sin contar sesiones abiertas. ADM-001 PASS.

## 25. Periodos administrativos

Máximo tres habilitados; intervalos [inicio, término), fronteras presentes/futuras y conflictos protegidos en servicio y PostgreSQL. Calendario y alertas de vencimiento a siete días. DUTY-001 PASS.

## 26. Vacaciones y suplencias

Suplente elegible y cobertura válida; conserva roles ordinarios y retorno. Edición, cancelación, alertas y conflicto probados. DUTY-002 PASS. Comprensión humana de fechas/conflictos NOT RUN.

## 27. Concurrencia administrativa

Ocho casos con conexiones PostgreSQL independientes: invitación, reset, TOTP, recuperación, contactos, nombramientos, habilitaciones y revocación contra escritura. Todos PASS; cinco casos inmobiliarios históricos también PASS. [Resultados](reports/F1.2/concurrency-results.json).

## 28. Protección del último administrador

Cobertura diferida considera cuenta, membresía, rol, MFA, nombramiento y periodo. Rechaza autoextensión, cambios retroactivos y pérdida de última cobertura. Bloqueos institucionales antes de usuario y tiempo de instrucción para vigencias. DUTY-003 PASS. Sin afirmar inviolabilidad frente a operadores privilegiados.

## 29. Bootstrap

Comando local confirmado para institución sintética sin nombramientos. Emite invitación; no preconfigura contraseña. Activación y MFA obligatorios; reenvío acotado al primero pendiente. EMG-001 PASS. La preparación de demostración ejerce el flujo.

## 30. Recuperación de emergencia

Comando técnico con rol de migración, motivo y correlación auditados. Solo escenarios sintéticos vigentes, contraseña y factor nuevos, sin prolongar periodos. Rol operativo sin acceso a tabla de emergencia. EMG-002 PASS.

## 31. Portal privado

Acceso, activación, MFA, recuperación, perfil, sesiones, usuarios, invitaciones, roles, nombramientos, calendario, empresas, áreas, especialidades y auditoría. Cuatro escenarios de navegador PASS. [21 capturas redactadas](reports/F1.2/screenshots/) incluyen las 20 solicitadas y texto ampliado; [manifiesto](reports/F1.2/screenshots-manifest.json). Sin afirmar revisión humana.

## 32. Administración inmobiliaria

Primitivas F1.1 con capacidad autorizada, UUID estable, estados y auditoría del actor. Creación, edición, renombre, traslado y denegación probados. REWEB-001–002 PASS. El catálogo original permanece intacto.

## 33. Importación y exportación web

XLSX máximo 5 MiB, archivo privado cifrado y recibo de 30 minutos ligado a usuario, institución, edificio, archivo y catálogo. Diferencias escapadas; rechazo de plan desactualizado antes de mostrar/aplicar. Aplicación atómica, confirmada, única; exportación autorizada y auditada.

XLSWEB-001–005 PASS. Limpieza explícita confinada probada solo en temporales de prueba, conservando recibos/auditoría; no ejecutada sobre respaldos/evidencias. [Flujo](docs/36-private-portal-and-excel.md).

## 34. API

REST /api/v1/: lecturas inmobiliarias con sesión definitiva y real_estate.view en ámbito autorizado. Mutaciones API denegadas; operaciones mediante portal/servicios. Rechazo anónimo, ordinario, filtros inválidos y acceso cruzado probado. API-001 PASS.

## 35. Auditoría

Solo adición, metadatos permitidos, actor, institución y correlación. Nueva migración audit 0008 liga contexto de seguridad; pruebas SQL directas. AUD-001 PASS. Logs Django/django.server usan metadatos seguros, sin mensajes arbitrarios ni trazas.

## 36. Seguridad PostgreSQL

Rol propietario/migración separado del rol operativo. Integración y restauración reales; privilegios y triggers conservados. DELETE/TRUNCATE rechazados al rol operativo y emergencia inaccesible. Sin SQLite ni retirada de controles para aprobar.

## 37. Accesibilidad

Semántica, etiquetas, errores, foco, salto, teclado, movimiento reducido y reflujo. **18 evaluaciones axe F1.2 sin violaciones detectadas**; pruebas automatizadas de teclado/móvil/texto CSS 200% aprobadas. No equivalen a zoom real, lector ni tacto físico. [14 comprobaciones humanas](reports/F1.2/manual-accessibility-checklist.md) NOT RUN.

## 38. Pruebas anteriores

**140 PASS: 100 Python, 13 Node y 27 Playwright.** Las 21 públicas y seis de catálogo sintético conservaron las comprobaciones de independencia con servicios detenidos. Casos históricos preservados; evidencia nueva en carpetas únicas.

## 39. Pruebas nuevas

**89 PASS: 81 Python, cuatro Node y cuatro Playwright.** JUnit/TAP/JSON respaldan las pruebas individuales; repeticiones, checks y mediciones no se suman al total.

Evidencia final: [Python](reports/F1.2/runs/20261206T065828Z-524125cd/pytest.xml), [Node/calidad](reports/F1.2/runs/20261206T070458Z-a5f731fc/quality-commands.json), [navegador](reports/F1.2/runs/20261206T070242675Z-b14ca89d/playwright-identity.json). Cero fallas finales.

## 40. Cobertura

**95.84% de líneas**, 3656 instrucciones, 152 sin cubrir; umbral 90% conservado. Alcance backend/apps, backend/config, scripts e infrastructure. Exclusiones anteriores de migraciones, configuración declarativa y entradas conservadas; migraciones probadas directamente en PostgreSQL. Tests/harnesses, dependencias y artefactos no son código productivo. Sin medición de ramas.

## 41. Rendimiento

15 usuarios sintéticos, 250 filas Excel. Medianas: autorización 14.842 ms (20 muestras), usuarios 16.689 ms, catálogo 17.473 ms, calendario 40.502 ms, dry-run 237.213 ms, exportación 224.49 ms. Aplicar 250 filas: **9886.02 ms, una muestra**. [Mediciones](reports/F1.2/performance.json); limitación para mayores volúmenes, sin percentil 95 ni certificación de capacidad.

## 42. Memoria

RSS inicial 98,168,832 bytes, pico 308,297,728 bytes (~294 MiB); host disponible 1,675,943,936 bytes al medir. Dos hashes simultáneos: 142.815 ms. No representa carga productiva ni consumo total de contenedores.

## 43. Auditorías de dependencias

Python resuelto por uv.lock y npm audit: **cero vulnerabilidades conocidas reportadas**. [Python](reports/F1.2/runs/audit-20261206T064548Z-a01a4e2e/python-dependencies.json), [npm](reports/F1.2/runs/audit-20261206T064548Z-a01a4e2e/npm-audit.json).

uv sync --locked, Ruff/formato, mypy, Django/migraciones, Node, Astro, artefactos estáticos y Compose: salida 0. check --deploy local emitió W004/W008/W012/W016/W018; se documentan y **no acreditan producción**.

## 44. Escaneo OCI

BLOCKED: Trivy/Grype no disponibles; sin instalación global. Build y salud de imágenes no equivalen a escaneo OCI. Docker efectivo y Ubuntu independiente NOT RUN.

## 45. Respaldos y restauraciones

PASS: restauración aislada restore_check_5cf1ecca8ba741d19847d1136ee6d32e. Datos/esquema, 15 asignaciones, cuatro triggers y privilegios comparados; operaciones destructivas rechazadas. Cinco credenciales MFA descifradas con clave separada; clave equivocada rechazada. [Evidencia](reports/F1.2/runs/20261206T065158Z-1c441982/identity-restore.json). Nunca sobre origen.

## 46. Retención

**19 dumps y 25 bases del proyecto conservados**, incluidas preparaciones fallidas y restauraciones. Ninguna limpieza. [Inventario](reports/F1.2/retention-inventory.json) y [propuesta](docs/38-retention-and-independent-custody.md); política no aprobada, retiro sujeto a autorización y dependencias de claves.

## 47. Custodia independiente

NOT RUN: sin transferencia a otro custodio/equipo. La restauración local verifica necesidad de clave, pero no recuperación tras perder el equipo. Faltan responsable, destino, protección, rotación y ensayo independiente.

## 48. Matriz de aceptación

[validations.json](reports/F1.2/validations.json): ID, estado, comando, evidencia y pruebas para todos los prefijos exigidos IDN–OPS. 53 PASS, cuatro NOT RUN, dos BLOCKED, uno NOT APPLICABLE. Preparación local lista para revisión; operación real BLOCKED.

## 49. Riesgos

R01–R29 conservados; R30–R35 añadidos en [registro](docs/14-risk-register.md). Continúan phishing, compromiso de correo/clave, operador privilegiado, política restrictiva, programación humana, temporales, accesibilidad y capacidad. Ningún riesgo cerrado solo por documentarlo.

## 50. Desviaciones

Se corrigieron CSRF/no-referrer, logs Django, MFA vencido, plan desactualizado, selector de ámbito, contadores/alertas y cobertura de mutaciones. Fallos intermedios, hipótesis de cabeceras/esperas y timeout transitorio Podman conservados; repeticiones posteriores PASS.

Podman rootless y proveedor Compose local documentado; reenvío API Docker de Windows defectuoso. HTTP/runserver/captura local no se presentan como despliegue productivo.

## 51. Bloqueos

OCI BLOCKED por herramienta ausente; operación real BLOCKED por controles productivos, privacidad, custodia e infraestructura pendientes. Accesibilidad humana F1.2, custodia y Docker/Ubuntu independiente NOT RUN. Publicación NOT APPLICABLE. Sin fallo crítico conocido pendiente en las ejecuciones finales.

## 52. Hash candidato

Candidato funcional F1.2: **193b3f42ca2ee579cdc59e0228ba82d706420a24**.

Incluye implementación, pruebas, documentación y evidencia consolidada. Este informe e instrucciones ampliadas son cierre documental posterior, sin cambiar código productivo. Sin baseline-f1.2.

## 53. Estado Git

Diff revisado contra baseline-f1.1; trabajo posterior del responsable preservado. Sin reescritura, push o cambio de remotos. Cierre posterior titulado «docs: record F1.2 candidate and validation closure»; su hash se informa aparte y se obtiene con git log -1 --format=%H -- results-F1.2.md.

.env, .cache, .venv, node_modules y backups excluidos. [Inspección del candidato](reports/F1.2/runs/20261206T071502Z-1d1f652d/distribution-check.json): cero coincidencias de secretos locales conocidos, rutas prohibidas o alteraciones históricas. No acredita ausencia universal de secretos. Evidencias conservadas byte a byte, incluidos finales de línea Windows.

[Comprobación del cierre](reports/F1.2/runs/20261206T072119Z-6be824ac/distribution-check.json): 769 archivos revisados, cero coincidencias, cero rutas prohibidas y cero diferencias históricas. Se verificaron además las 56 secciones, enlaces locales, siete JSON obligatorios y 21 capturas.

## 54. Estado de servicios y volúmenes

Imágenes finales construidas; db/backend/public saludables antes de detener. Backend UID 10001, raíz no escribible, clave legible/no escribible y volumen privado escribible; sin privilegios elevados. HTTP local y build de enlace público al portal verificados.

**Tres servicios detenidos.** Volúmenes astronexus-cmc_postgres-data y astronexus-cmc_identity-private conservados. Máquina Podman compartida y otros proyectos intactos. [Cierre operativo](reports/F1.2/runs/20261206T071033Z-05e92e3d/operations-close.json).

## 55. Instrucciones de reproducción

Desde la raíz, arrancar la entrega configurada:

    $env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
    uv sync --locked
    uv run python scripts/compose.py up -d --no-build

Portal: http://127.0.0.1:8000/portal/login/ . Sitio: http://127.0.0.1:4321/ . Base original sin usuarios.

Demostración nueva en base separada:

    $env:PORTAL_ORIGIN = 'http://127.0.0.1:8001'
    uv run python tests/prepare_identity_demo.py
    uv run python tests/run_identity_demo.py

Portal sintético: http://127.0.0.1:8001/portal/login/ . La preparación crea administrador inicial mediante bootstrap/activación/MFA y conserva cada base anterior. Credenciales únicamente en la fixture privada indicada por .cache/f12-active-demo.json. Playwright consume invitaciones; preparar una nueva demostración para repetir.

El [procedimiento completo](docs/37-local-identity-operations.md) selecciona base/rutas privadas e incluye creación manual de institución sintética y bootstrap_administrator --institution UUID --email persona@example.test --confirm. No usar el UUID del catálogo original.

Buzón en ese mismo contexto: uv run python backend/manage.py local_mailbox; elegir UUID de entrega y ejecutar local_mailbox --open UUID mediante backend/manage.py. Abrir enlace, completar perfil/contraseña y confirmar MFA; el UUID de entrega difiere del de invitación.

Suplencias: entrar como administrador sintético, nombrar suplente, completar cuenta/rol/MFA, abrir Programar vacaciones y suplencia, elegir periodo, suplente, inicio/regreso/motivo y confirmar. Revisar contadores, conflicto y retorno.

Validar con uv run pytest, Ruff/mypy y quality-commands.json. Playwright público/catálogo requiere detener los servicios; identidad requiere PostgreSQL y fixture nueva. Medir con tests/measure_identity_demo.py y restaurar con tests/restore_identity_demo.py.

Finalizar servidor host con Ctrl+C y servicios con uv run python scripts/compose.py stop. No retirar volúmenes, dumps, bases ni claves.

## 56. Preparación para F1.3

F1.2 disponible para revisión y pruebas humanas. **F1.3 no iniciada.** Sin titularidad, ocupación, arrendamientos, tickets, documentos, avisos, IA, notificaciones externas o acceso físico. Sin publicación, despliegue ni baseline-f1.2. Siguiente fase solo tras revisión y autorización explícita.
