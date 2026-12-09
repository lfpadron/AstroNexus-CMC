# Roadmap y gates

| Fase | Entregable | Estado autorizado |
|---|---|---|
| F0.0 | Línea base funcional y arquitectura | Aceptada con reservas documentadas |
| F0.1 | Fundamentos técnicos | Aceptada con reservas; estado histórico WARNING preservado |
| F0.2A + F0.2B | Línea base Git local y home institucional Astro | Aceptada con reservas en mandato F1.1; publicación excluida |
| F1.1A–D | Catálogo, comandos locales, Excel, API protegida y demo sintética | Autorizada en mandato F1.1; sin web operativa ni integración externa |
| F1.2A-E | Identidad, MFA, permisos, sesiones y portal administrativo | Aceptada con reservas por mandato F1.3 |
| F1.3A-E | Padrón, titularidad, representación, ocupación, comité y Excel | Aceptada con reservas por mandato F2 |
| F2A–F2F | Tickets, ciclos, portal, evidencias privadas, cierre y Excel | Aceptada con reservas por mandato F3 |
| F3A–F3G | Documentos, audiencias, lectura, búsqueda y antimalware local | Autorizada por mandato F3; operación real y publicación bloqueadas |
| F3.1A–F3.1F | Preview 0.1: demostración integral local persistente | Autorizada por mandato F3.1 |
| F4 | Avisos, calendario e IA | Futuro |
| F5 | Notificaciones y tableros | Futuro |
| F6 | PWA y estabilización | Futuro |
| F7 | Flutter Android/iOS | Futuro |

Cada gate exige alcance explícito, criterios, implementación, validación, regresión acumulativa, actualización documental/riesgos, informe y aprobación. No comenzar fase siguiente automáticamente.

F0.2 permite DEMO con recursos pendientes identificados. Publicación requiere recursos oficiales, dirección/contacto confirmados, contenido/privacidad aprobados y autorización explícita. DEC-007–011 ya fueron ratificadas documentalmente; sus funciones permanecen en fases futuras. F1.2 debe resolver MFA/recuperación y límite administrativo. DEC-010 exige completar, validar y autorizar la integración antes de activar la condición de catálogo maestro. F1.1 se rige por DEC-012–016. F1.2 requiere nueva autorización.

La urgencia no autoriza reducir validación ni introducir funcionalidades fuera de alcance. Los fundamentos se entregan con limitaciones explícitas cuando una actividad externa esté bloqueada; las actividades independientes continúan.


## Cierre de implementación F1.1

F1.1A+B+C+D implementada y preparada para revisión local con reservas explícitas en results-F1.1.md. No equivale a aceptación final ni autoriza F1.2. No se crea baseline-f1.1, no se publica ni se integra control de acceso.


## Autorización F1.2 — 2026-12-05

El mandato F1.2 acepta F1.1 con reservas y autoriza F1.2A–E. baseline-f1.1 apunta al cierre documental aceptado; cambios posteriores legítimos del responsable se conservan. F1.3 requiere nueva autorización. El alcance permite correo capturado localmente y administración sintética, sin entrega real ni operación productiva.


## Avance F1.2 — 6 de diciembre de 2026

F1.2A–E implementada para revisión local; su informe es results-F1.2.md. Este estado no constituye aceptación ni autoriza F1.3, publicación o baseline-f1.2.

## Autorización F1.3 — 6 de diciembre de 2026

El nuevo mandato acepta F1.2 con reservas y autoriza F1.3A–E. `baseline-f1.2` apunta al cierre documental fea85df6eff18dbf8e3b410cea62a0bbbd282643; el candidato funcional es 193b3f42ca2ee579cdc59e0228ba82d706420a24. Los apartados anteriores conservan su contexto histórico. Los cambios posteriores y las evidencias existentes permanecen intactos. DEC-025–032 quedan ratificadas. Lector de pantalla y alto contraste F1.2 se registran como resultados reportados por el responsable, con el alcance preciso de cada criterio. La operación real, publicación, F2 y baseline-f1.3 requieren autorización posterior.


## Autorización F2

El mandato F2 acepta F1.3 con reservas y validación visual satisfactoria, autoriza F2A–F2F y ratifica DEC-033–047. baseline-f1.3 apunta al cierre documental 91f1d2d205a89c7b8d4dfd09aff9756aa2f689ef. La aceptación humana F1.3 se registra separadamente en reports/F2/f13-acceptance-and-accessibility.json, sin alterar informes históricos ni trasladarla a F2. No iniciar F3, crear baseline-f2, programar tareas persistentes o publicar.

## Candidato local F2A–F2F

Implementación y evidencias consolidadas en [results-F2.md](../results-F2.md), con resultado WARNING: 468 pruebas únicas aprobadas y reservas humanas/productivas explícitas. F2 queda disponible para revisión del responsable; no equivale a aceptación de baseline-f2 ni autoriza F3. Se conservan bases, volúmenes, respaldos, claves y archivos privados; los servicios del proyecto terminan detenidos.

## Autorización F3 — 7 de diciembre de 2026

El mandato acepta F2 con reservas y revisión visual satisfactoria, autoriza F3A–F3G y DEC-048–062. `baseline-f2` apunta al cierre documental aceptado `43411a89513227966fd8788e5e8480356d3dc084`; el commit posterior del responsable `a9f8fe7` conserva dos evidencias históricas, sin cambios funcionales. Once verificaciones humanas F2 se registran como PASS reportado y cuatro siguen NOT RUN, en `reports/F3/f2-acceptance-and-accessibility.json`; no se atribuyen a F3. Las restricciones anteriores conservan su contexto histórico. No se autoriza F4, publicación, operación institucional real, scheduler persistente ni baseline-f3.

## Candidato local F3A–F3G

Implementación y evidencias consolidadas en [results-F3.md](../results-F3.md), con clasificación WARNING: 729 pruebas únicas aprobadas, cobertura combinada 90.54%, restauración aislada y preservación histórica verificadas. Permanecen abiertos el motor antimalware real, escaneo OCI, revisión humana y custodia independiente. El candidato funcional es `4b4b8265d9b95231ebe8d09699baf2514d7c0c4d`; el cierre documental se registra por separado. Servicios del proyecto detenidos, recursos conservados y máquina compartida preservada. No se crea baseline-f3 ni se inicia F4.


## Autorización F3.1 — 9 de diciembre de 2026

El responsable acepta F3 con reservas y reporta validación funcional satisfactoria sin desviaciones observadas. Se conserva WARNING histórico. Autoriza F3.1A–F3.1F, DEC-063–072 y UX-003–005. `baseline-f3` apunta al cierre documental `9da3cfc4c8770a98c216343645da256f038fef83`; el commit posterior legítimo `6f274006e03f3dd7d294ca7c8fffb19069286590` se conserva. Aceptación humana separada en `reports/F3.1/f3-acceptance-and-accessibility.json`, sin transferir resultados a F3.1. Se autoriza integración local Nginx/Astro/Django, copia aislada persistente, lanzadores, respaldo/restauración y reset no destructivo. No se autoriza F4, publicación, datos reales ni baseline-f3.1. Las prohibiciones de baseline-f3 de apartados anteriores describen el alcance histórico, reemplazado en este punto por la autorización expresa.

## Entrega F3.1 para revisión

Preview 0.1 integra entrada pública, autenticación, funciones por permisos y una demo persistente. El [informe F3.1](../results-F3.1.md) conserva resultados ejecutados, intentos fallidos, reservas y SHAs. La preservación estricta de la base original queda FAIL por un evento sintético agregado por una prueba histórica, ya aislada; los 59 eventos anteriores y los restantes orígenes conservan hashes. Esta desviación requiere revisión expresa, no aceptación automática. LAN segura, antimalware real, revisión humana y custodia independiente siguen pendientes. No se crea baseline-f3.1 ni se inicia F4.
