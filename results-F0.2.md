# AstroNexus CMC — resultados F0.2A + F0.2B

Fecha de entrega: 4 de diciembre de 2026, America/Mexico_City. Evidencias con timestamps UTC cuando aplica. Desarrollador: Astrogato Labs. Corte candidato para revisión del responsable; sin aprobación institucional de F0.2.

## 1. Resumen ejecutivo

**Estado general: WARNING. Demostración local: PASS. Publicación institucional: BLOCKED.** Portal Astro estático implementado, configurable y probado, con recursos provisionales inequívocos. 83 casos automatizados aprobados: 48 acumulados y 35 nuevos; cero fallos finales. Se mantienen seis validaciones humanas, Docker y Ubuntu independiente pendientes. No hay despliegue ni trabajo F1.1.

## 2. Estado inicial del repositorio

Rama main inicializada sin commits, archivos rastreados ni remotos. Se inspeccionaron instrucciones, informe, arquitectura, riesgos, decisiones, lockfiles, configuración, fuentes, artefactos y entorno. Los 105 archivos del manifiesto histórico coincidieron; también se conservó el propio manifiesto, para 106 archivos iniciales. Git tenía correo configurado y faltaba nombre; el responsable proporcionó `lfpadron`. Solo se configuró la identidad local, conservando el correo sin reproducirlo aquí.

Diferencia operativa: la máquina Podman existente estaba detenida/no accesible; se inició sin crear otra. Se encontraron el volumen y las tres parejas dump/base esperadas, sin contenedores activos del proyecto. No se encontraron logotipo ni fotos oficiales. Evidencia: [inspección inicial](reports/F0.2/initial-inspection.json).

## 3. Resultado de línea base Git

Se verificaron archivos, exclusiones, secretos conocidos y tamaños; se incorporó una lista explícita revisada, sin `git add .`. El índice se comparó byte a byte por SHA-256 con el inventario inicial. Se fijó `core.autocrlf=false` solo en este repositorio para conservar esos bytes. No se cambió configuración global ni historial existente.

## 4. Commit histórico

`648c0763de993373c8483600a490fe2be39d6c72`

Mensaje: `chore: establish accepted F0.0-F0.1 technical baseline`. Contiene exclusivamente la entrega original F0.0/F0.1. Su estado histórico sigue siendo WARNING, con 44 pruebas Python, cuatro Playwright y cobertura 98.02%.

## 5. Etiqueta baseline-f0.1

Etiqueta anotada `baseline-f0.1`, sin sustitución forzada. Su anotación conserva aceptación con reservas y validaciones pendientes. No existe `baseline-f0.2`; un candidato no constituye aceptación institucional.

## 6. Ratificación DEC-007 a DEC-011

Commit separado: `b8d3ca8e8d7a2b39c231c9bd7b4b68fee51e9d94`, `docs: ratify DEC-007 through DEC-011`.

Se actualizaron registro, alcance, modelo, catálogo, documentos, lecturas, integración, criterios, roadmap y AGENTS. Cuatro eventos separados y confirmación por versión; snapshot de todos los consultorios sin duplicar personas; varios representantes con cuentas personales; catálogo maestro condicionado a integración completada/validada/autorizada; histórico autorizado de revocados con excepciones. DEC-001–006 se mantienen. Estas funciones no se implementaron y otras decisiones operativas siguen pendientes.

## 7. Archivos protegidos

Protección estricta del informe `results-F0.0-F0.1.md` y los 14 archivos históricos directamente bajo `reports/`. Inventario y hashes en [integridad](reports/F0.2/integrity-check.json). También se verificaron sin cambios el backend completo, migraciones, controles de auditoría, privilegios, Compose, pruebas Python originales y lockfiles.

## 8. Integridad histórica

PASS: SHA-256 actual coincide con inspección previa al primer commit para todos los archivos protegidos. No se movieron ni sobrescribieron evidencias históricas. Las nuevas rutas de pytest, cobertura, Playwright y backup apuntan a F0.2. El [manifiesto de línea base](reports/F0.2/baseline-manifest.json) registra commit, etiqueta, fecha, archivos, hashes, exclusiones, regresión y reservas.

## 9. Respaldos y restauraciones

Se conservaron tres dumps/bases F0.1 y se generaron dos parejas adicionales por regresión F0.2. Total: cinco dumps, cinco bases `restore_check_*`, un volumen `astronexus-cmc_postgres-data`. [Inventario](reports/F0.2/retention-inventory.json) con identificador, ubicación, tamaño, fecha disponible, propósito, origen y clase. PostgreSQL no expone la fecha exacta de creación de las bases; se registra desconocida y no se deduce de la fecha del dump. Los tamaños físicos son observaciones del momento, no prueba de identidad de datos.

Política preliminar en [docs/24](docs/24-test-artifact-retention.md): distingue línea base, operativo, temporal sintético, restauración y evidencia protegida. No hay limpieza automática ni eliminación autorizada en esta fase. No se ejecutaron drop, prune, down -v ni restauraciones sobre origen.

## 10. Archivos creados y modificados

[Inventario del corte](reports/F0.2/change-inventory.json). Lista final exacta reproducible: `git diff --name-status baseline-f0.1 HEAD`. Grupos: configuración/esquema; componentes/layout/rutas/estilos Astro; validadores y pruebas; servidor estático y Containerfile; destinos de reportes; guías, riesgos, ADR y evidencias F0.2. Se conservan las dependencias fijadas; ningún paquete agregado o actualizado.

Justificación de sustituciones: la página técnica F0.1 se convierte en portal institucional; sus garantías de accesibilidad permanecen. El servidor Python agrega una 404 real en lugar del error genérico. El backup cambia solo su destino de reporte para proteger el histórico. Exclusiones ampliadas para cachés anidadas, credenciales/temporales y artefactos locales.

## 11. Arquitectura del portal

Astro estático existente; cero JavaScript de aplicación distribuido, sin SSR, React/Vue, CMS ni APIs de negocio nuevas. Configuración única en raíz; esquema cerrado validado antes del build. HTML/CSS/assets se sirven sin Django/PostgreSQL. La composición admite otra identidad, una o dos fotos y secciones configurables. No hay módulos futuros vacíos. [Arquitectura del sitio](docs/22-institutional-website.md), ADR-005.

## 12. Componentes implementados

Base: idioma, títulos, Open Graph, canonical condicionado, aviso DEMO y salto. Header: identidad y navegación simple. InstitutionalImage: recursos con alt/dimensiones/prioridad o marcador HTML. Contact: ubicación parcial separada de dirección postal y enlaces solo para contactos confirmados. Footer: privacidad y créditos configurables. Se reutilizó la escala/tokens de F0.1 con ajustes responsivos y ocho colores institucionales configurables.

## 13. Rutas disponibles

| Ruta | Resultado |
|---|---|
| `/` | Información institucional y ambos accesos |
| `/acceso/` | Portal privado en preparación, sin formulario ni credenciales |
| `/aviso-de-privacidad/` | Aviso pendiente identificado como no aprobado |
| Ruta inexistente | Página accesible y HTTP 404 real |
| `/robots.txt` | Disallow en DEMO |

## 14. Configuración institucional

`institution.json` conserva los campos compartidos con Django y amplía nombre corto, recursos, alt, dimensiones, colores, textos, ubicación, contactos, enlaces, privacidad, créditos, visibilidad y aprobación. Estados confirmed/provisional/pending/unavailable. Se rechazan campos desconocidos, tipos/formas inválidos, recursos fuera del directorio público y enlaces peligrosos. No es un verificador de veracidad ni un CMS. [Guía de edición](docs/23-institutional-content-guide.md).

## 15. Recursos oficiales pendientes

Logo, favicon, fotografías autorizadas y sus alternativas; colores/textos aprobados; dirección postal completa; teléfono y correo; aviso de privacidad aprobado; dominio y autorización de publicación trazable. Campus Revolución 1225, torre CMC y Ciudad de México/México son la información parcial conocida. No se dedujeron colonia, CP, alcaldía, coordenadas, servicios ni especialidades.

## 16. Modalidad DEMO

PASS: build Windows y Linux, cuatro páginas, robots y favicon provisional. Banner visible, noindex/nofollow, sin canonical ficticio, sin cuentas, captura, rastreo o solicitudes externas ordinarias. Construcción ordinaria: 7 archivos, 19,462 bytes sin comprimir; sin fotos oficiales aún. `robots.txt` y noindex no son controles de seguridad.

## 17. Preparación para publicación

BLOCKED: faltan 11 requisitos detectados. `npm.cmd --prefix frontend/public-site run build:publication` termina con código 1 antes de generar contenido. Este rechazo esperado es PASS del mecanismo HP-018. Una configuración completa exclusivamente sintética sí valida y se construye en salida aislada, sin modificar el sitio ordinario ni desplegar. Una aprobación técnica no crea autorización institucional.

## 18. Pruebas anteriores ejecutadas

48/48: 44 Python y cuatro Playwright. Se ejecutaron antes del commit histórico, preservando expectativas antiguas con salidas separadas, y nuevamente dentro de la batería final. Evidencias [regresión](reports/F0.2/regression/) y Playwright. Las adaptaciones individuales de presentación están documentadas en docs/22; no se eliminaron tests ni debilitaron seguridad, SQL de auditoría, permisos o restauración.

## 19. Pruebas nuevas ejecutadas

35/35: cinco casos Python del servidor estático, 13 Node de configuración/build y 17 Playwright institucionales. Batería final completa: 49 Python + 13 Node + 21 navegador = **83 casos**, sin contar dos veces la regresión previa. Comandos y rutas en [validations.json](reports/F0.2/validations.json).

También pasaron uv sync --locked, uv lock --check, Ruff check/format, mypy, Django check, makemigrations --check --dry-run y migrate --check; npm ci, auditorías pip-audit/npm audit, inspección del dist, Compose y build Linux. Auditorías sin vulnerabilidades reportadas; no equivalen a escaneo OCI ni a ausencia absoluta de vulnerabilidades.

## 20. Fallos y comprobaciones no ejecutadas

Cero tests fallidos finales. Una primera ejecución Playwright terminó 20/21: axe detectó nombre accesible distinto del texto visible y banner fuera de landmarks; ambos corregidos, evidencia inicial preservada y segunda ejecución 21/21. También se corrigieron durante desarrollo una ruta de import al prerender y una anotación de tipo del servidor. No se desactivaron reglas para aprobar.

NOT RUN: seis revisiones humanas, Docker efectivo, host Ubuntu independiente e INP válido. Publicación BLOCKED por recursos/aprobaciones. No se considera un fallo inesperado el rechazo de PUBLICATION incompleta. Comparaciones de whitespace iniciales detectaron CRLF históricos: se preservaron sus bytes, sin afirmar que ese check histórico hubiera pasado; el diff nuevo se revisó y corrigió.

## 21. Cobertura Python

**96.07% (318/331 sentencias)**, umbral 90% mantenido. Incluye ahora el servidor estático propio, por eso no se compara como si fuera el mismo denominador de 98.02% F0.1. Exclusiones heredadas: migraciones declarativas, configuración/arranque y módulos vacíos; el propio esquema de auditoría se prueba directamente en PostgreSQL. No se añadieron exclusiones para ocultar el código del servidor. CLI y ramas residuales explican líneas no cubiertas. No mide cobertura Astro/JavaScript.

## 22. Playwright y axe-core

21/21 PASS en Chromium local. Axe sobre inicio, acceso, privacidad, 404 y detalle desplegado: cero violaciones finales detectadas. Teclado real automatizado, salto, foco de 3px, controles objetivo 44×44, seis resoluciones de 320×568 a 1920×1080, horizontal 844×390, fuente 200%, reduced motion y forced colors. Sin trampas detectadas. No se declara conformidad completa WCAG por automatización.

## 23. Validaciones humanas pendientes

MAN-A11Y-001 a 006: NOT RUN. [Guía paso a paso](reports/F0.2/manual-accessibility-checklist.md) con preparación, pasos, resultado, aprobación, observaciones y estado. Se solicita al responsable completar teclado integral, lector de pantalla, zoom, reflujo/orientación, contraste/estados y táctil real. Las imágenes fueron inspeccionadas por el asistente, no por una persona evaluadora.

## 24. Rendimiento

Muestra única de laboratorio local en Chromium, 1280×720, sin limitación artificial de red/CPU: LCP 68 ms, CLS 0. INP no medido válidamente; no hay datos de campo. Resultados orientativos de una demo sin fotografías definitivas, no predicen producción ni dispositivos reales. [Evidencia](reports/F0.2/performance.json).

## 25. Capturas

[Directorio de capturas](reports/F0.2/screenshots/): home-desktop, home-laptop, home-tablet, home-mobile, home-mobile-small, home-mobile-375, access-mobile, privacy-desktop, not-found, home-zoom-200, home-high-contrast y foundation-regression (PNG). Nueve capturas requeridas inspeccionadas visualmente por el asistente: jerarquía clara, recursos pendientes visibles, sin recortes/solapamientos observados. La combinación de fuente 200% y viewport 320 divide palabras y alarga la página; requiere revisión humana de comodidad y zoom real. [Registro](reports/F0.2/visual-review.json).

## 26. Podman y Docker

PASS: imagen pública construida y ejecutada en Podman rootless; UID 10001:10001, no privilegiada, rootfs de solo lectura, puerto host 127.0.0.1:4321 y health healthy. HTTP 200 en rutas válidas, 404 real en inexistente; nosniff y no-referrer locales. Proveedor `.venv/Scripts/podman-compose.exe` mediante wrapper del proyecto. El canal predeterminado de Docker Compose/Podman Windows continúa no operativo. Sintaxis `docker compose config --quiet` PASS; ejecución Docker NOT RUN, sin instalar motor.

## 27. Portabilidad

Astro Windows y contenedor Linux PASS. Backend y dependencias conservados: Python 3.14.3, Django 5.2.20, PostgreSQL 17.12; Node 24.14.0, npm 11.9.0 y Astro 7.4.14 del lockfile. Ubuntu independiente NOT RUN: no hay entorno autorizado. Se usaron pathlib y rutas portables; no se instalaron herramientas globales. El build Linux no se presenta como prueba de host Ubuntu.

## 28. Respaldo y restauración de regresión

Dos ejecuciones reales: previa a baseline y final. `backup-baseline.json` y `backup.json` en regression registran dumps, SHA-256, tablas/conteos/digests, coincidencia restaurada y origen intacto. Restauración en bases separadas, no SQLite ni simulación. Se preservaron privilegios de migración/operación y triggers de auditoría. Los nuevos artefactos permanecen inventariados; no hay datos personales reales introducidos.

## 29. Matriz de aceptación

56 criterios F0.2 PASS: GIT-001–012 (12), RET-001–003 (3), HP-001–024 (24) y HP-A11Y-001–017 (17), en su alcance técnico/documental. Seis MAN-A11Y NOT RUN. Cada criterio conserva ID, estado, comando y evidencia en [validations.json](reports/F0.2/validations.json); tabla en [docs/15](docs/15-acceptance-criteria.md). Se incluye snapshot de criterios históricos sin convertir su WARNING en PASS ni afirmar repetición de todos los procedimientos históricos de infraestructura.

## 30. Riesgos nuevos o modificados

R01–R25 conservados. Actualización de evidencias para confidencialidad, integración, historial, lectura, accesibilidad, motores, portabilidad, secretos, restauración, dependencias, alcance y cachés. R26: confusión de identidad/contenido provisional con oficial; R27: acumulación y custodia de artefactos sintéticos. Permanecen abiertos. [Registro](docs/14-risk-register.md). 25 documentos numerados y cinco ADR al cierre.

## 31. Desviaciones

No hay activos oficiales: se usan HTML/CSS y favicon provisional, sin logotipo inventado ni torre ficticia. Se conserva servidor Python local, extendido por necesidad de 404 accesible; no se cambia arquitectura Compose. La evidencia histórica no se reorganizó. La copia de la prueba histórica alojó inicialmente su JSON en un subdirectorio del frontend; se copió al directorio F0.2 correcto y la copia local auxiliar quedó ignorada, sin borrar datos. Windows npm ci se ejecutó con --ignore-scripts; el build Linux ejecutó npm ci ordinario. No se agregaron dependencias. Solo los nuevos reportes F0.2 normalizaron finales de línea a LF y espacios finales del contexto de error generado; no se alteraron resultados ni evidencias históricas F0.1.

## 32. Bloqueos y limitaciones

Publicación depende de recursos, veracidad, derechos y aprobaciones de CMC, privacidad, dominio e infraestructura autorizada. Header CSP futuro documentado, no activo en producción; estilos inline requieren tratamiento explícito. No hay servidor de producción ni integración privada. Se mantienen revisión humana, Docker, Ubuntu, INP y escaneo OCI pendientes. Git y backups locales no equivalen a custodia independiente. La política de retención es preliminar, no permiso de borrado.

## 33. Commit candidato F0.2

0bceb5cff56ab7a8f52cc58ad7c2b4d073f6a0c0

Mensaje autorizado: `feat: implement accessible institutional website for AstroNexus CMC`. El hash se registra después de crear el commit, en un cierre documental separado, evitando autorreferencia y sin reescribir historial. No se crea etiqueta baseline-f0.2 ni se publica remoto.

## 34. Estado final del árbol Git

Rama main, sin remotos. El cierre documental registra el candidato anterior y mantiene el código probado. El resultado de `git status --porcelain`, HEAD y etiqueta se guarda tras el último commit en el recibo local `reports/F0.2/candidate-commit.json`, deliberadamente ignorado para evitar una cadena de hashes autorreferentes. Los artefactos locales excluidos permanecen en disco. Historial y staging se revisaron sin reset/clean/amend ni force.

## 35. Servicios, contenedores y volúmenes finales

Servicios del proyecto detenidos con `uv run python scripts/compose.py down`. Inventario final sin contenedores del proyecto y puertos 4321, 8000, 55432 cerrados. Volumen PostgreSQL y cinco dumps conservados; cinco restauraciones comprobadas antes de detener. Se dejó la máquina Podman existente disponible, sin detener otros proyectos. El proveedor avisó que backend no existía porque no se había iniciado; se comprobó el resultado final, no solo el comando. [Evidencia](reports/F0.2/final-services.json).

## 36. Visualización local exacta

Desde `C:\Users\lfpad\Documents\Scripts\AstroNexus-CMC`:

```powershell
npm.cmd --prefix frontend/public-site ci
npm.cmd --prefix frontend/public-site run build
npm.cmd --prefix frontend/public-site run preview -- --host 127.0.0.1 --port 4321
```

Abrir **<http://127.0.0.1:4321/>**. Con dist y dependencias existentes basta la tercera orden. No se requiere backend ni PostgreSQL. Ctrl+C detiene preview. La vista local se comprobó y se solicitó abrir en Codex durante la ejecución; al cierre está detenida por mandato. Alternativa Podman y pruebas en README/docs/22.

## 37. Preparación para F1.1

Se entrega F0.2 para revisión, no se inicia F1.1. La base permite evaluar la siguiente fase cuando el responsable acepte este corte, decida sobre reservas y autorice explícitamente el catálogo/importación. Recursos pendientes no impiden la demostración técnica, pero bloquean publicación. Ninguna función de autenticación, negocio, control de acceso o fases posteriores fue adelantada.
