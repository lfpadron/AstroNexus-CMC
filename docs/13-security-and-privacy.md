# Seguridad y privacidad

Línea base inspirada en OWASP: mínimo privilegio, denegación por defecto, autorización de objetos en servidor, transacciones, validación explícita y separación de secretos/entornos. No constituye certificación de seguridad ni dictamen de cumplimiento legal en México.

| Amenaza/control | F0.1 | Antes de operación real |
|---|---|---|
| Autenticación y sesiones | Hash Django, sesiones de servidor, cookies HttpOnly/SameSite, sin alta pública | Invitación atómica, MFA de administradores, bloqueo/rate limit, revocación, recuperación |
| CSRF/XSS | Middleware CSRF, templates con escape, Astro estático; sin formularios operativos | Probar cada endpoint mutante; CSP según scripts reales |
| SQL injection | ORM y parámetros; identificadores SQL compuestos con psycopg.sql | Revisar consultas nuevas/importación |
| BOLA/IDOR/escalamiento | DenyAll; no recursos de negocio expuestos | Matriz de objetos, instituciones, relaciones y pruebas adversariales |
| Secretos | `.env` generado localmente, ignorado; sin secretos en imágenes ni reportes | Gestor institucional, rotación, accesos y recuperación |
| Producción | DEBUG falso, SSL redirect, cookies seguras, HSTS, hosts explícitos, TLS DB verify-full | Proxy, certificados, WSGI, MFA, hardening y revisión de despliegue |
| Archivos | Sin uploads ni storage | Cuarentena, MIME real, límites, antivirus, descarga autorizada, prevenir adjuntos clínicos |
| Datos/logs | UUID, auditoría con valores cerrados, logs técnicos sin texto libre | Retención aprobada, acceso mínimo y alertas |
| DB | Operación sin DDL, migrador separado, rol bootstrap fuera de app | Migrador sin CREATEDB, credenciales de emergencia bajo custodia |
| Dependencias | uv/npm lockfiles, revisión en reporte | Actualizaciones periódicas y análisis de imágenes/SO |
| Respaldo | Dump local/restauración aislada | Cifrado, copias fuera del host, restauración periódica y simulacro |

Administrar cuentas no otorga acceso a finanzas. Los permisos Django de modelo no sustituyen audiencias de negocio. No exponer `/admin/` ni presentar consola como portal ordinario.

La revisión mexicana futura debe identificar responsable/encargados, aviso de privacidad, finalidades, consentimiento/base aplicable, derechos ARCO, transferencias, contratos, retención, incidentes y excepciones legales de eliminación. No se emite interpretación legal específica ni se declara cumplimiento integral. Se requiere asesoría competente con normativa vigente antes de operar.

Cuentas de dominio, hosting, repositorios, correo, certificados, backups y proveedores deben estar bajo titularidad/control institucional con custodios de reemplazo; nunca depender exclusivamente de una persona/proveedor. Sesiones y caches privadas deberán limpiarse/revocarse al cambiar permisos o cerrar sesión. Sin caché PWA en F0.1.

Fuentes primarias de ingeniería: [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/), [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/). Referencias de diseño; no validación exhaustiva ASVS.

## Frontera local F1.1

Administración mediante CLI con confirmación explícita, credenciales operativas y contexto development/test. API denegada incluso con autenticación o DEBUG. Excel limitado, sin fórmulas/macros/enlaces externos; planes revalidados bajo bloqueo. El acceso a credenciales locales implica confianza administrativa del host, no autentica a la persona. No hay datos clínicos ni integración externa.


## Avance F1.2 — 6 de diciembre de 2026

F1.2 incorpora Argon2id, TOTP cifrado, sesiones revocables, permisos por servidor, límites PostgreSQL y transporte de formularios sin Referer. Ver documentos 33, 34 y 39; no se habilitaron correo real ni producción.

## Implementación documental F3 — actualización autorizada

F3 deniega por defecto por permiso, rol permitido en la categoría, ámbito y audiencia vigentes; el rol técnico no adquiere documentos por administrar cuentas. Se vuelven a verificar sesión y relaciones dentro de la frontera transaccional. Los archivos originales quedan cifrados, con hash y diagnóstico; la cuarentena no es una carpeta web. PDF activo y XLSX con contenido externo o contenedores desproporcionados se rechazan. La extracción ocurre en proceso acotado; no hay OCR. Véanse [antimalware](63-local-antimalware.md), [almacenamiento](64-document-private-storage.md) y riesgos R69–R92.
