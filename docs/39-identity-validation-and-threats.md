# Validación y amenazas de F1.2

`reports/F1.2/validations.json` conserva correspondencia entre criterio estable, prueba individual, comando, estado y evidencia. Los prefijos IDN, MEM, RBAC, INV, PWD, AUTH, MFA, REC, EMAIL, SES, ADM, DUTY, EMG, ORG, REWEB, XLSWEB, API, AUD, SEC, A11Y, CONC, BAK, REG y OPS separan dominios. Las repeticiones no aumentan el conteo de pruebas únicas. Los resultados fallidos quedan disponibles junto con la corrección y la repetición.

Se ejecutan las 100 pruebas Python, 13 Node y 27 Playwright anteriores junto con las nuevas. La prueba histórica de serialización se adapta preparando una sesión con concesión explícita; conserva todas sus expectativas. Las rutas de informes se cambian a ejecuciones únicas F1.2. Las exclusiones de cobertura siguen siendo las anteriores: migraciones/configuración declarativa e inicializadores; los scripts de validación de esta fase son fixtures bajo tests, no funciones productivas ocultas a cobertura.

| Amenaza | Control y evidencia | Límite |
|---|---|---|
| Fuerza bruta/enumeración | Respuestas genéricas, Argon2, límites PostgreSQL por cuenta/IP/global | IP no sustituye identidad; probar capacidad real antes de producción |
| Filtración de enlace | Digest, fragmento retirado, no-referrer/no-store, buzón privado cifrado | El responsable debe proteger dispositivos, mensajes y capturas |
| Repetición TOTP/códigos/tokens | Contadores, consumo atómico, pruebas con dos conexiones | TOTP no resiste phishing; passkeys fuera de alcance |
| Sesión vieja y escalamiento | Rotación, versión, permisos en servidor, revocación transaccional | Un operador técnico privilegiado controla la infraestructura |
| Conflictos/ausencia administrativa | Límites en todos los cortes futuros, bloqueo institucional y cobertura diferida | Configuración institucional real y recuperación sin vigencias requieren autorización |
| SQL directo | Roles separados, sin DELETE/TRUNCATE operativo, triggers de ámbitos/auditoría/credenciales | No equivale a inviolabilidad frente a superusuario |
| Carga Excel maliciosa o desactualizada | Límites, validación F1.1, cifrado, vínculo de usuario/ámbito/hash/plan/contexto, transacción | No abrir archivos ajenos fuera del flujo controlado |
| Exposición personal | Filtrado institucional y selectores minimizados, auditoría sin contenido | Autorizados aún deben aplicar minimización institucional |
| Error técnico con datos sensibles | Formato de logs limitado a metadatos y errores HTML genéricos | No imprimir excepciones ni habilitar logs SQL en operación |
| Autenticación inaccesible | Teclado, gestores, pegar, mostrar/ocultar, alternativa QR, errores y avisos | Revisión humana/lector/táctil F1.2 aún no ejecutada |

Hallazgos resueltos: contador temporal evaluado desde inicio de transacción; orden de bloqueos de promoción de sesión frente a revocación; revisión Excel después de cambios de catálogo; no-referrer incompatible con POST nativo; logging Django heredado sin formato seguro. Las pruebas PostgreSQL y de navegador retienen la evidencia correspondiente. El timeout de una ejecución de respaldo no se presentó como PASS: se conservó y se repitió aisladamente.

Las mediciones son locales, con muestras pequeñas y máximo dos hashes concurrentes. No estiman percentiles fiables ni certifican carga productiva. La importación de 250 filas tarda del orden de diez segundos en este equipo; está dentro de una transacción y requiere medir con el volumen y hardware futuros. El objetivo de cobertura permanece ≥90%, sin rebajas.

Docker/Ubuntu como entorno operativo independiente, scanner OCI disponible con base de vulnerabilidades, custodia externa y revisión humana no se sustituyen por documentación ni simulación. Sus estados concretos se consignan en el informe. No hay autorización para publicar ni para F1.3.
