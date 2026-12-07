# Validación y límites de F1.3

La trazabilidad ejecutada está en `reports/F1.3/validations.json`. Cada caso conserva identificador, estado, comando y evidencia. Los XML de pytest, JSON de Playwright y fallos intermedios se conservan en directorios únicos; no se suman repeticiones como casos nuevos.

La base histórica contiene 181 pruebas Python, 17 Node y 31 Playwright. La evolución del comité por DEC-031 se detalla en `40-registry-architecture.md`. Las 96 pruebas Python nuevas cubren padrón, vínculos, SQL directo, Excel hostil, rollback, permisos, portal, identidad y 13 carreras. Se agregan tres recorridos Playwright F1.3, con 22 capturas y análisis axe por pantalla.

## Integridad y seguridad

Las restricciones se probaron en PostgreSQL real, incluyendo referencias institucionales, titular exclusivo físico/moral, periodos, porcentajes, duplicados, historial inmutable, contexto de auditoría y rechazo de datos personales en sus metadatos. Los 13 casos concurrentes F1.3 usan conexiones independientes. Se preservan las ocho carreras de identidad y cinco de catálogo.

La matriz de permisos contiene resultados observados por rol/permiso, además de nombramiento vigente y terminado. Las pruebas complementarias comprueban IDOR, ámbito de torre, permiso retirado, revisión consumida/vencida, cambio de contexto y origen múltiple. No se presume que una ruta API tiene autorización por el hecho de existir.

OBS-025 se mitiga con pruebas de identidad vinculada a padrón: conflicto de nuevo correo, cambio de correo sin cambio de UUID, suspensión/reactivación, invitación de cuenta activa con contraseña y MFA existentes, revocación de sesión específica y límite absoluto. Se conserva medición histórica de líneas y se añade cobertura de ramas separada. Quedan ramas sin cubrir; no se declara cobertura completa de seguridad.

## Rendimiento

Las mediciones incluyen generación de las siete plantillas, simulaciones individuales e integral, aplicación inicial y repetida, exportación, permisos, consultorios propios y relaciones. Se registra SQL y RSS. Las listas paginadas de 25 elementos usan consultas relacionadas y la resolución reúne orígenes sin consultar un inmueble por cada relación. El reporte distingue el lote inicial de 1602 filas de una repetición idempotente; no son cargas equivalentes.

El muestreo de RSS cada 10 ms de la ronda detallada puede omitir picos breves; el lote inicial registra RSS al terminar. No se mide concurrencia productiva ni capacidad sostenible. La serialización institucional y los controles de PostgreSQL se conservan aunque tengan coste. R47 sigue abierto.

## Accesibilidad y operación

Axe, teclado, foco, reflujo a 320 píxeles y texto al 200% son comprobaciones automatizadas. La corrección del encabezado permite envolver texto y evita desbordamiento. La revisión humana de lectura de pantalla, controles táctiles, comprensión de copropiedad/facultades, fechas, errores y confirmaciones continúa NOT RUN para F1.3.

La aceptación humana F1.2 se registra aparte en `f12-acceptance-and-accessibility.json`. No se trasladan esas aprobaciones a F1.3 ni se inventan navegador, dispositivo, fecha, mediciones u observadores.

La restauración aislada compara datos y esquema y verifica privilegios ordinarios, triggers y factores MFA con clave separada; una clave distinta no descifra. Esto no prueba custodia externa. La inspección histórica comprueba hashes de evidencias, migraciones, dumps y claves iniciales y conserva los 17 consultorios originales sin usuarios añadidos.

Continúan pendientes cinco advertencias de `check --deploy` del entorno HTTP local, escaneo OCI, Docker efectivo, Ubuntu independiente, HTTPS/correo productivos, privacidad y recuperación institucional, retención definitiva, custodia externa y capacidad real. Las auditorías de dependencias no sustituyen escaneo OCI ni autorización de operación. F2 permanece sin iniciar.
