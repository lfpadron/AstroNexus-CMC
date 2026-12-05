# Alcance funcional aprobado

| Módulo | Alcance del proyecto | Estado F0.1 | Documento |
|---|---|---|---|
| M00 Fundamentos | Arquitectura, configuración, seguridad, auditoría, infraestructura, pruebas y recuperación | Implementado; validación en informe | 02, 11, 13, 19–21 |
| M01 Portal público | Astro, identidad CMC, logotipo y fotos autorizadas, información institucional, dirección, contacto, «Médicos y propietarios», acceso administrativo, privacidad | F0.2 autoriza home estático DEMO y validación de publicación; sin publicar | 02, 18, 22–23 |
| M02 Identidad | Invitación, contactos, roles, perfiles, recuperación, MFA administrativo | Solo usuario UUID/correo | 04 |
| M03 Inmobiliario | Institución, campus, edificio, pisos, consultorios, ocupación, propiedad e importación Excel | Documentado, sin tablas | 05 |
| M04 Tickets | Atención por áreas, evidencia, cierre, rebote, supervisión e historial | Documentado | 06 |
| M05 Documentos | Versiones, vigencia, audiencias, historial y lectura | Documentado | 07–08 |
| M06 Avisos y calendario | Avisos, eventos y apoyo IA con revisión humana | Documentado; sin IA invocada | 09 |
| M07 Notificaciones | Centro basado en eventos, internas y correo; otros canales posteriores | Documentado; correo dummy | 10 |
| M08 Tableros | Indicadores con permisos y datos de origen | Documentado | Este documento |
| M09 PWA | Portal responsivo e instalable en Android/iOS, políticas de caché segura | Preparación conceptual | 02, 13 |
| M10 Móvil | Flutter Android/iOS, misma REST | Preparación contractual | 12 |

M01 será estático y disponible aunque el backend esté caído. No se publicará promoción médica adicional sin autorizaciones. No se dispone de logotipo/fotos oficiales, contacto ni aviso de privacidad aprobado; no se inventan.

M08: tickets por estado y área; antigüedad; tiempos de atención/resolución; rebotes; cierres automáticos; consultas y confirmaciones documentales; cumplimiento por piso/consultorio. Evitar totales duplicados por múltiples vinculaciones. Identificar datos de demostración y denominadores, fecha de corte y alcance de permisos. Las métricas todavía no están implementadas.

**Actualización F0.2:** DEC-007 distingue visualización de avisos, consulta, descarga y confirmación de una versión. DEC-008 conserva todas las vinculaciones vigentes sin seleccionar consultorio y sin duplicar personas. DEC-009 admite varios representantes con cuentas personales y atribución individual. DEC-010 condiciona el catálogo maestro a integración validada y autorizada. DEC-011 oculta revocados sin sustitución en vista ordinaria, manteniendo histórico autorizado salvo restricción excepcional. Son especificaciones ratificadas, todavía no implementadas.

**Excluido ahora:** catálogo operativo, invitaciones, roles completos, MFA, tickets, documentos y lectura, IA, calendario, notificaciones reales, directorio médico público, PWA completa, Flutter, Telegram, control de acceso, pantallas, facturación, suscripciones, SaaS comercial, necesidades/propuestas de mejora y producción. No incorporar dependencias preventivamente.

## Corte autorizado F1.1

F0.0–F0.2 aceptadas con reservas. Se autoriza jerarquía Institution/Campus/Building/Floor/Office, bootstrap idempotente PB/1–11 sin consultorios inventados, servicios auditados, comandos locales con confirmación, Excel validado/dry-run/aplicación atómica, API preparada pero denegada y demo web sintética aislada. DEC-012–016 definen unicidad por torre, importación incremental y cambios explícitos por UUID. Sin administración web real, integración externa ni funciones F1.2.
