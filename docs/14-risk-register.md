# Registro inicial de riesgos

P/I: probabilidad/impacto A=alta, M=media, B=baja. Responsables propuestos, aún no personas designadas. Todo riesgo permanece **abierto** salvo evidencia parcial indicada; documentación sola no lo mitiga. Evidencia detallada en informe y `reports/validations.json`.

| ID | Riesgo / descripción | P/I | Mitigación prevista o parcial | Responsable propuesto | Fase | Estado/evidencia | Residual |
|---|---|---|---|---|---|---|---|
| R01 | Publicación accidental confidencial | M/A | Audiencias, revisión, revocación urgente, sin publicación en F0 | Seguridad/publicador | F3 | Abierto; diseño | Error humano |
| R02 | Acceso indebido a finanzas | M/A | Permiso por documento sin bypass sysadmin; pruebas BOLA | Seguridad | F1/F3 | Abierto; DenyAll probado | Audiencias futuras |
| R03 | Resumen IA incorrecto | A/A | Aprobación humana, enlace al original, campos ambiguos | Comité/publicador | F4 | Abierto; sin IA | Error de revisión |
| R04 | Pérdida de acceso administrativo | M/A | Máximo tres, MFA, recuperación doble control | Sistemas/institución | F1.2 | Abierto; sin cuentas admin | Custodia humana |
| R05 | Adjuntos clínicos accidentales | A/A | Advertencia, minimización, cuarentena y restricción | Privacidad | F2/F3 | Abierto; sin uploads | Clasificación imperfecta |
| R06 | Incompatibilidad con control de acceso | M/A | Contratos y comparación autorizada de esquemas | Arquitectura | F1.1 | Abierto; no comparación | Catálogo maestro pendiente |
| R07 | Pérdida de historial | M/A | UUID, no cascadas, auditoría y backups restaurados | Sistemas | F0–F3 | Parcial; AUD/BAK en reporte | Host único |
| R08 | Invitación al destinatario incorrecto | M/A | Vista previa, confirmación de dirección, un uso y revocación | Administración | F1.2 | Abierto | Dirección equivocada válida |
| R09 | Manipulación documental | M/A | Versiones inmutables, hash, privilegios y evidencia | Seguridad | F3 | Abierto; base AUD no cubre documentos | DB privilegiada |
| R10 | Confundir consulta y lectura | A/M | Eventos separados y lenguaje claro | Comité | F3 | Abierto; DEC-007/008 | No prueba comprensión |
| R11 | Dependencia de IA | M/M | Publicación y agenda manual independientes | Arquitectura | F4 | Abierto | Calidad/servicio tercero |
| R12 | Retraso de aplicaciones móviles | M/M | Web responsiva/PWA antes de Flutter | Producto | F6/F7 | Abierto | Tiendas externas |
| R13 | Pérdida de control institucional | M/A | Titularidad institucional y custodios | Comité | Todas | Abierto | Proveedor/personas |
| R14 | Barreras de accesibilidad | A/A | Tokens, HTML, axe, teclado y revisión humana | UX/QA | Todas | Parcial; Playwright, manual pendiente | Lectores/táctil |
| R15 | Diferencias Podman/Docker | A/M | Compose OCI, proveedor local fijado y pruebas por motor | DevOps | F0.1 | Confirmado canal Windows ausente; alternativa local | Docker sin motor |
| R16 | Diferencias Windows/Linux | M/M | pathlib, scripts portables, contenedores Linux | DevOps/QA | F0.1+ | Validación real en reporte | Host Ubuntu pendiente |
| R17 | Exposición de secretos | M/A | .env ignorado, redacción, permisos y revisión de fuentes | Seguridad | Todas | Parcial; revisión en reporte | Acceso local al host |
| R18 | Acceso entre instituciones | M/A | Filtro institucional y pruebas adversariales antes de segunda | Seguridad/arquitectura | Antes de segunda | Abierto; no multi-tenant | Sin aislamiento comercial |
| R19 | Carreras críticas | M/A | Locks, constraints, idempotencia, tests concurrentes | Backend/QA | F1/F2/F3 | Abierto; solo unicidad inicial | Flujos no construidos |
| R20 | Backups no restaurables | M/A | Restore aislado, conteos/digests y origen intacto | DevOps | F0.1+ | Parcial; BAK en reporte | Cifrado/offsite pendientes |
| R21 | Prompt injection documental | A/A | Datos no confiables, sin tools privilegiadas, revisión | Seguridad/IA | F4 | Abierto; sin IA | Ataques nuevos |
| R22 | Filtración por avisos/caché | M/A | Mensaje mínimo, reevaluar permiso, no caché privada | Backend/móvil | F3–F7 | Abierto; health no-store | Clientes externos |
| R23 | Dependencias vulnerables/incompatibles | A/A | Lockfiles, auditorías, builds y actualización | DevOps | Todas | Evidencia de auditorías en reporte | Bases OCI no escaneadas |
| R24 | Alcance crece por urgencia | A/M | Gate por fase y criterios estables | Responsable proyecto | Todas | Parcial; F0 acotada | Cambios sin revisión |
| R25 | Formateador alcanza caché de terceros | M/M | Excluir caches explícitamente y reconstruir entorno limpio | Desarrollo | F0.1 | Corregido; uv reinstalado desde caché nueva | Nuevas rutas de artefactos |

Revisar riesgos en cada fase; no cerrar por un documento aprobado. Registrar responsable real, fecha, prueba y riesgo aceptado cuando se ratifiquen.

## Actualización F0.2 — 2026-12-04

Se conservan R01–R25. Esta actualización añade evidencia; no cierra riesgos ni cambia retrospectivamente el informe anterior.

| ID | Evidencia o cambio | Estado residual |
|---|---|---|
| R01 | Build PUBLICATION rechaza 11 requisitos pendientes; DEMO sin captura ni recursos remotos | Abierto: flags no autentican aprobación; revisión institucional requerida |
| R06 | DEC-010 ratificada condicionada; ningún otro proyecto inspeccionado ni integrado | Abierto: integración futura pendiente |
| R07 | Commit histórico, etiqueta anotada y manifiesto; 15 informes/evidencias históricos idénticos | Parcial: Git local sigue en un solo host, sin respaldo externo autorizado |
| R10 | DEC-007/008 aprobadas documentalmente; cuatro eventos y snapshot explícitos | Abierto: implementación y semántica de estadísticas futuras |
| R14 | 21 Playwright aprobados; axe cuatro rutas y detalle; seis revisiones humanas NOT RUN | Parcial: NVDA, zoom humano y táctil real pendientes; no conformidad completa |
| R15 | Build/HTTP/404 en Podman y Compose sintáctico aprobados | Abierto: Docker sin daemon y canal Windows predeterminado no operativo |
| R16 | Build Astro Windows y contenedor Linux aprobado | Parcial: Ubuntu independiente NOT RUN |
| R17 | Escaneo de archivos versionables y dist contra secretos locales; ignores y contenedor sin .env | Parcial: no garantiza detectar secretos futuros desconocidos |
| R20 | Dos nuevas restauraciones aisladas con conteos/digests; origen intacto; cinco dumps conservados | Parcial: cifrado, offsite, RPO/RTO y custodia siguen pendientes |
| R23 | Sin dependencias nuevas; lockfiles idénticos; pip-audit y npm audit sin vulnerabilidades reportadas | Parcial: no equivale a escaneo de bases OCI ni ausencia absoluta de vulnerabilidades |
| R24 | F0.2 terminada para revisión; no F1.1, no remoto ni publicación | Abierto: siguiente fase requiere autorización |
| R25 | Cachés anidadas excluidas de análisis/contexto de contenedores; no edición de dependencias | Mitigación mantenida; supervisar nuevas rutas |
| R26 | Identidad o contacto provisional confundido con información oficial; M/A; UX/contenido institucional | Abierto: aviso DEMO, recursos etiquetados, contacto sin enlaces falsos y gate; faltan activos/aprobaciones de CMC |
| R27 | Acumulación de dumps/bases sintéticos y pérdida de control de retención; M/M; DevOps/responsable | Abierto: inventario y política preliminar, sin limpieza; requiere custodia/plazos y autorización específica |

R26 se refiere a veracidad/identidad pública, diferente de confidencialidad R01; R27 se refiere a conservación excesiva/clasificación, diferente de restaurabilidad R20. No se duplican como riesgos nuevos las limitaciones de accesibilidad, motores o backups.

## Actualización F1.1 — 2026-12-04

R01–R27 conservan su historial. R14: F0.2 humano reportado PASS; F1.1 manual pendiente. R19: carreras PostgreSQL ejecutadas, bloqueo acotado por edificio; falta carga productiva. R20: respaldo previo y restauraciones con dominio/ACL verificados; cifrado/offsite siguen pendientes. R23: openpyxl/defusedxml y validación JSON Schema añadidos con lock; auditorías actuales en F1.1, sin certificación de imágenes base. R27: inventario ampliado sin limpieza. R15/R16: Podman Linux y Windows ejecutados; Docker daemon/Ubuntu independientes pendientes. R06/DEC-010: contrato sin integración real.

| ID | Riesgo / P/I | Mitigación ejecutada | Responsable propuesto | Residual |
|---|---|---|---|---|
| R28 | Archivo Excel hostil o pérdida de significado al interpretar tipos / M/A | Límites ZIP/XML, validación estricta, texto literal, pruebas adversariales y ceros iniciales | Backend/seguridad | Parser de terceros y archivos nuevos; no certificación absoluta |
| R29 | Plan revisado aplicado sobre archivo/contexto distinto / M/A | Huellas, reconstrucción bajo bloqueo, transacción y pruebas de planes obsoletos | Backend/operador local | Operador puede confirmar datos semánticamente equivocados; hash no es firma ni autenticación |

R28 se refiere al parser/intercambio, no duplica R23 de dependencias. R29 se refiere a vigencia/revisión del lote; R19 mantiene las carreras generales y R17 la custodia de credenciales. Ambos abiertos con mitigación verificada, no cerrados por documentación.

### Acceso al portal desde la red local — 2026-12-04

R17: a petición del responsable, `iniciar_sistema.bat` sirve la DEMO estática en
las interfaces IPv4 de la computadora (`0.0.0.0:4321`) para acceso desde el
celular. Usar una red de confianza y permitir Node.js únicamente en el perfil
privado del firewall. El script no cambia reglas del firewall ni inicia Django
o PostgreSQL. El comando npm `preview` conserva su escucha en loopback. Residual:
otros equipos con conectividad al puerto pueden consultar el portal mientras
esté activo; no hay autenticación en esta vista previa estática. No constituye
publicación institucional. Evidencia: `reports/F1.1/lan-launcher-validation.md`.


## F1.2 — riesgos específicos y estado residual

| ID | Riesgo | Mitigación ejecutada | Residual / responsable propuesto |
|---|---|---|---|
| R30 | Phishing o pérdida de MFA | TOTP cifrado, códigos de un solo uso, recuperación restringida y prueba con clave separada | Custodia independiente y phishing pendientes; seguridad institucional |
| R31 | Sesiones obsoletas y escalamiento | Versiones, rotación, permisos por servidor y bloqueos de revocación | Operador privilegiado y carga real; backend/seguridad |
| R32 | Conflictos temporales o falta de cobertura | 4/3, fronteras futuras, último administrador y suplencia atómica | Recuperación institucional sin vigencias fuera de operación autorizada; comité |
| R33 | Exposición en formularios/temporales | no-referrer, transporte CSRF, cifrado y UUID/TTL, logs de metadatos | Necesidad de JavaScript y protección del dispositivo; backend/operador |
| R34 | Autenticación inaccesible | Axe, teclado/reflujo automatizados, gestores, alternativas QR y errores | Lector de pantalla/táctil/comprensión humanos F1.2 NOT RUN; responsable |
| R35 | Capacidad de memoria y demora de importación | Medición local, concurrencia de hashes máxima dos, importación atómica | 250 filas ~10 s, sin certificación productiva; infraestructura |

R14 conserva la aceptación humana F1.1 reportada por el responsable; no cubre F1.2. R17 incluye clave MFA fuera del dump, aún en el mismo equipo. R20/R27 conservan todos los dumps/restauraciones y propuesta de retención sin aprobación. R23 requiere scanner OCI efectivo; no confundir auditoría de paquetes de aplicación con imagen base. R15/R16 mantienen Docker/Ubuntu independientes pendientes.

## F1.3 — riesgos del padrón y sus relaciones

Todos los riesgos siguientes permanecen abiertos con mitigación; documentarlos o aprobar pruebas sintéticas no los cierra.

| ID | Riesgo | Control y residual | Responsable propuesto |
|---|---|---|---|
| R36 | Personas duplicadas o vínculo con cuenta equivocada | UUID y referencia permanentes, vínculo explícito único, sin coincidencia aproximada; verificar identidad administrativa sigue siendo humano | Administración |
| R37 | Confundir clasificación, rol y propiedad | Autoridades separadas, permisos por servidor y relaciones vigentes; el dato institucional puede capturarse incorrectamente | Administración/backend |
| R38 | Titularidad o copropiedad incompleta | FK exclusiva, historial y porcentaje opcional sin reparto; no certifica escritura, cuota, voto ni completitud jurídica | Responsable institucional |
| R39 | Representación excesiva o vencida | Facultades y ámbito explícitos, intersección con propiedad actual y revocación por origen; revisar la legitimidad del nombramiento | Administración/seguridad |
| R40 | Ocupación vencida o acceso ajeno | Periodos, identidad de sesión, ámbitos y controles directos PostgreSQL; no constituye acceso físico | Backend/seguridad |
| R41 | Comité sin nombramiento vigente | Rol más nombramiento temporal, sin autoadjudicación ni límites 4/3 trasladados; nombramientos requieren responsable institucional | Comité |
| R42 | Lotes parciales, referencias ambiguas o privilegios importados | Simulación conjunta, identificadores estables, transacción y rollback; revisión humana de diferencias necesaria | Administración/backend |
| R43 | Archivos hostiles y dependencias entre hojas | Límites ZIP/XML, catálogo cerrado, pruebas adversariales y plan reconstruido; parser de terceros y amenazas futuras | Seguridad |
| R44 | Exposición de padrón o exportaciones masivas | Permisos por dominio, cifrado temporal, no-store y preferencias desactivadas; custodia del archivo descargado queda a cargo del autorizado | Privacidad institucional |
| R45 | Acumulación de dumps, bases y claves | Inventario y candidatos documentales sin limpieza; política de retención y custodia independiente pendientes | Infraestructura/comité |
| R46 | Formularios de relaciones inaccesibles o dependientes de JS | Componentes semánticos, axe, teclado y reflujo; revisión humana específica pendiente, OBS-026 conservada | Accesibilidad |
| R47 | Demora de lote grande y consultas repetidas | Medición de tiempos, SQL y RSS; bloqueo institucional y validaciones completas conservados; sin certificación de capacidad | Backend/infraestructura |

## F2 — tickets, evidencias y análisis

Probabilidad e impacto son estimaciones técnicas, no frecuencias medidas. Todos permanecen abiertos con mitigación. Evidencias bajo `reports/F2/`; documentar controles no cierra reservas productivas.

| ID | Riesgo | Probabilidad / impacto | Mitigación y evidencia | Responsable propuesto | Residual / estado |
|---|---|---|---|---|---|
| R48 | Confundir ticket, ciclo y rebote | Media / alta | Folio permanente, filas Rn y coherencia SQL; ticket-cycle-validation.json | Backend / institución | Comprensión humana pendiente; abierto |
| R49 | Vencimiento interpretado como satisfacción | Alta / alta | Tipo de cierre separado y avisos; automatic-close-validation.json | Institución | F2-A11Y-MAN-009 pendiente; abierto |
| R50 | Operación después de revocación | Media / alta | Autorización fresca y carreras en ambos órdenes; concurrency-results.json | Seguridad | Operador privilegiado y latencia; abierto |
| R51 | Representación excesiva o herencia de tickets por propiedad | Media / alta | Facultades expresas, ámbito y vigencia; permission-matrix.json | Administración | Comprobación humana del mandato; abierto |
| R52 | Archivo malicioso | Alta / alta | Parser acotado y solo bytes sintéticos autorizados; attachment-security.json | Seguridad | Sin antimalware efectivo; archivos reales bloqueados; abierto |
| R53 | Inconsistencia entre archivos y base | Media / alta | Temporales de un uso, hashes y pruebas antes/después de commit; attachment-security.json | Backend | Huérfanos retenidos, limpieza pendiente; abierto |
| R54 | Fuga de notas o evidencias internas | Media / alta | Permisos separados y revalidación; permission-matrix.json | Privacidad | Custodia de copias descargadas; abierto |
| R55 | Excel ambiguo, fórmulas inyectadas o truncado | Media / alta | Tipos literales, tres hojas y rechazo de límites; export-validation.json | Supervisión | Interpretación y custodia del receptor; abierto |
| R56 | Consumo excesivo de memoria o bloqueo | Media / alta | Límites, paginación, medición SQL/RSS; performance.json | Infraestructura | Historial en memoria, capacidad no certificada; abierto |
| R57 | Cierre automático no ejecutado | Media / media | Lotes confirmados e idempotentes; automatic-close-validation.json | Operación | No se instala scheduler; abierto |
| R58 | Formularios o selector inaccesibles | Media / alta | Semántica, axe, teclado y reflujo; screenshots-manifest.json | Accesibilidad | Quince verificaciones humanas NOT RUN; abierto |
| R59 | Pérdida conjunta de respaldo y claves | Media / alta | Restauración DB/archivos/clave; restore-validation.json | Custodia | Mismo equipo, custodia externa pendiente; abierto |
| R60 | Retención indefinida de artefactos | Alta / media | Inventario sin eliminaciones; retention-inventory.json | Comité / infraestructura | Política aprobada pendiente; abierto |
| R61 | Prioridad crítica confundida con emergencia | Media / alta | Aviso explícito sin promesa SLA | Institución | F2-A11Y-MAN-015 pendiente; abierto |
| R62 | Auditoría incompatible con controles anteriores | Baja / alta | Migraciones, 512 bytes, vocabulario cerrado y SQL directo | Seguridad | Privilegios del operador del motor; abierto |
| R63 | Inclusión accidental de datos clínicos | Media / alta | Avisos de alcance, datos exclusivamente sintéticos, notas restringidas y descarga privada; attachment-security.json | Privacidad institucional | El texto libre requiere disciplina y revisión humana; abierto |
| R64 | Cierre prematuro, doble cierre o doble rebote | Media / alta | Frontera temporal estricta, versión y bloqueo; automatic-close-validation.json y concurrency-results.json | Backend / operación | Intercalaciones no exhaustivas y reloj del servidor; abierto |
| R65 | Folios repetidos o pérdida de historia | Baja / alta | Secuencia transaccional, UUID y guardas inmutables; ticket-cycle-validation.json | Backend | Recuperación ante fallos del motor fuera de este equipo pendiente; abierto |
| R66 | Área receptora sin responsable tras transferencia | Alta / media | Transferencia deja explícitamente pendiente de toma; bandeja e indicador sin responsable; performance.json | Coordinación | Seguimiento operativo humano necesario; abierto |
| R67 | Indicadores usados como satisfacción, SLA o evaluación laboral | Media / alta | Tickets únicos separados de ciclos y cierres por tipo; export-validation.json y docs/52-ticket-indicators.md | Comité / supervisión | Interpretación institucional pendiente; abierto |
| R68 | Crecimiento de archivos privados y huérfanos | Alta / media | Límites acumulados y reconciliación de solo lectura; attachment-security.json y retention-inventory.json | Infraestructura / custodia | Sin limpieza automática ni política aprobada; abierto |

## Riesgos agregados por F3 — sin cerrar R01–R68

Los responsables son propuestos. Ningún control implementado equivale a aceptación del riesgo. Las rutas de evidencia siguientes pertenecen a `reports/F3/`; su estado ejecutado se consulta en `validations.json` y en cada ejecución conservada.

| ID | Riesgo | Probabilidad | Impacto | Mitigación y evidencia | Responsable propuesto | Estado y residual |
|---|---|---|---|---|---|---|
| R69 | Publicación accidental confidencial | Media | Alto | Revisión exacta, aprobación y audiencia; document-lifecycle-validation.json | Publicación / privacidad | Abierto; error humano y copias descargadas. |
| R70 | Audiencia incorrecta | Media | Alto | Grupos explícitos, AND/OR correlacionados y previsualización; audience-validation.json | Custodia / institución | Abierto; configuración institucional pendiente. |
| R71 | Autoaprobación indebida | Baja | Alto | Separación y revalidación del aprobador; document-lifecycle-validation.json | Seguridad | Abierto; operador privilegiado dentro de confianza. |
| R72 | Sustitución incorrecta de versión | Baja | Alto | UUID, cadena, revisión y transacción; document-version-validation.json | Backend | Abierto; recuperación externa pendiente. |
| R73 | Confusión entre periodo y vigencia | Media | Medio | Campos y etiquetas separados; F3-A11Y-MAN-008 | Institución / accesibilidad | Abierto; comprensión humana NOT RUN. |
| R74 | Revocación incompleta | Media | Alto | Sin retorno implícito a versión anterior; concurrency-results.json | Seguridad | Abierto; no retira copias existentes. |
| R75 | Exposición por búsqueda | Baja | Alto | Autorizar antes de buscar y contar; search-validation.json | Backend / privacidad | Abierto; ampliaciones futuras requieren igual frontera. |
| R76 | Fragmentos no autorizados | Baja | Alto | Proyección acotada, escapado y estado vigente; search-validation.json | Seguridad | Abierto; no usar índice como fuente pública. |
| R77 | Archivo malicioso | Alta | Alto | Motor local y fallo cerrado; antimalware-validation.json, attachment-security.json | Seguridad | Abierto; motor real BLOCKED, archivos reales no autorizados. |
| R78 | Firmas vencidas | Media | Alto | Antigüedad y generación verificadas; antimalware-validation.json | Operación | Abierto; actualización y recuperación reales pendientes. |
| R79 | Agotamiento de memoria | Alta | Alto | Límite OCI/parser/export y guardián del host; performance.json | Infraestructura | Abierto; margen reducido observado, sin certificación de capacidad. |
| R80 | Fallo de almacenamiento | Media | Alto | Cifrado, conciliación y conservación de huérfanos; attachment-security.json | Infraestructura | Abierto; atomicidad disco/DB no distribuida. |
| R81 | Corrupción de archivos | Media | Alto | Hash/tamaño exactos y rechazo de discrepancia; integrity-check.json | Custodia | Abierto; dependencia de referencia y claves confiables. |
| R82 | Pérdida de claves | Media | Alto | Restauración DB+archivos+clave; restore-validation.json | Custodia independiente | Abierto; copia externa no validada. |
| R83 | Copias previamente descargadas | Alta | Alto | Permisos, auditoría y guía de manejo; reading-traceability-validation.json | Privacidad / receptor | Abierto; la aplicación no recupera copias. |
| R84 | Lectura atribuida a otro | Baja | Alto | Actor real y facultad de representación explícita; reading-traceability-validation.json | Institución / backend | Abierto; uso compartido de credenciales debe evitarse operativamente. |
| R85 | Doble contabilización | Baja | Medio | Usuario+versión único y relaciones separadas; concurrency-results.json, export-validation.json | Supervisión | Abierto; interpretación de filas requiere revisión. |
| R86 | Interpretación jurídica de confirmación | Media | Alto | Aviso de alcance y acción expresa; F3-A11Y-MAN-009 | Institución | Abierto; no acredita comprensión ni firma jurídica. |
| R87 | PDF inaccesible | Alta | Alto | Estado de extracción y guía; F3-A11Y-MAN-002 | Publicación / accesibilidad | Abierto; parser seguro no certifica accesibilidad. |
| R88 | Datos de pacientes cargados por error | Media | Alto | Alcance no clínico, revisión y restricción; attachment-security.json | Privacidad institucional | Abierto; el contenido requiere disciplina y revisión humana. |
| R89 | Publicación programada no ejecutada | Media | Medio | Comando explícito y reporte por ejecución; document-lifecycle-validation.json | Operación | Abierto; no se instala scheduler. |
| R90 | Acumulación de cuarentenas y respaldos | Alta | Medio | Inventario, límites y conciliación sin borrado; retention-inventory.json | Custodia / infraestructura | Abierto; falta política aprobada de eliminación. |
| R91 | Contención institucional | Media | Alto | Mediciones SQL/RSS, tiempo y carreras; performance.json, concurrency-results.json | Backend / infraestructura | Abierto; serialización limita concurrencia. |
| R92 | Dependencia del motor antimalware | Alta | Alto | Estado explícito, rechazo y operación manual; antimalware-validation.json | Operación / seguridad | Abierto; disponibilidad real pendiente. |

## Reservas Preview 0.1 — F3.1

| ID | Riesgo | Control y evidencia | Estado / responsable |
|---|---|---|---|
| R93 | Una prueba histórica escribe en la base original | Se identificó un evento sintético adicional; prueba corregida para clonar origen y comprobar hashes. `reports/F3.1/preservation-deviation.md` | Abierto a revisión del responsable; no borrar auditoría para ocultarlo. |
| R94 | DNS del proxy obsoleto tras reiniciar backend | Upstream con resolución dinámica de red interna; caída y recuperación reales verificadas | Mitigado localmente; no certifica alta disponibilidad. |
| R95 | Permisos POSIX insuficientes en bind de Windows | Volumen Linux por instancia, UID 10001, snapshots conservados y verificados | Mitigado; no eliminar volumen ni llave. |
| R96 | Credenciales iniciales confundidas con estado actual | CSV privado identifica instancia, roles iniciales, vigencia y MFA; autorización actual en servidor | Abierto a disciplina del operador. |
| R97 | LAN insegura o dispositivo físico no validado | Solo 127.0.0.1; LAN BLOCKED, sin bypass de TLS/firewall | Abierto; requiere configuración confiable y prueba física. |
| R98 | Confundir axe con aceptación humana | 20 criterios humanos NOT RUN separados de F3 y de automatización | Abierto; responsable institucional. |
| R99 | Pérdida de laptop o de llave | Respaldo/restauración local a otro destino verificados; custodia separada local | Abierto; copia externa independiente NOT RUN. |
| R100 | Recursos limitados o acumulación de artefactos | Guardia 1 GiB RAM/3 GiB disco, límites OCI, inventario sin borrados | Abierto; capacidad productiva no evaluada. |

## Complemento del control Textual — 9 de diciembre de 2026

- R96: el botón de CSV reutiliza la exportación privada y requiere Excel detectado; el registro de la TUI nunca incluye las credenciales. La apertura del archivo no actualiza contraseñas ni permisos.
- R97 actualizado por autorización explícita del 9 de diciembre de 2026: Network muestra la IP LAN configurada para HTTP de prueba. El tráfico no está cifrado; solo se permiten datos sintéticos. El reenvío queda limitado a una IP y su subred, sin abrir backend/PostgreSQL ni modificar firewall. La conexión desde un dispositivo físico se verifica por separado; el perfil de Windows y el aislamiento del router pueden bloquearla.
- R98: piloto automático y capturas de terminal no sustituyen revisión humana ni lector de pantalla.
- R100: la TUI bloquea construcción, encendido y respaldo con menos de 1 GiB de RAM o 3 GiB de disco; conserva el apagado disponible. Se observó el bloqueo real por memoria durante la validación.
- Consulta de estado incompleta: se deniegan mutaciones cuando Podman no responde o hay contenedores ajenos; se distingue ese estado de una demo detenida. Se repite la consulta antes de cada acción y se conserva el bloqueo propio de Preview.
- Cierre forzado de la terminal: no equivale a cancelación segura. El cierre normal queda bloqueado durante operaciones; después de un cierre forzado se debe consultar el estado.
- Estado visual: la consulta de 60 segundos conserva los botones durante su ejecución; por ello el estado mostrado puede tener hasta un intervalo de antigüedad. Cada acción lo valida de nuevo. Las respuestas anteriores a una acción se descartan para evitar revertir su resultado.
- La auditoría npm de esta ejecución reportó cuatro dependencias con avisos moderados en la cadena Astro/svgo/css-select/css-what. El lockfile JavaScript no cambió; la propuesta automática implica cambiar la versión principal de Astro. Queda pendiente evaluación separada, sin aplicar degradaciones automáticas ni suprimir la auditoría.
