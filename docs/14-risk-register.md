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
