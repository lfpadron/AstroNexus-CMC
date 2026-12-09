# AstroNexus CMC — F3.1A–F3.1F · Preview 0.1

Entrega local del 9 de diciembre de 2026. Producto de Astrogato Labs. Datos exclusivamente sintéticos. No es un expediente clínico.

## 1. Resumen ejecutivo

Estado **WARNING, para revisión del responsable**. Preview integra portal público, autenticación única, permisos efectivos y una instancia persistente. Los resultados ejecutados se consolidan en [validations.json](reports/F3.1/validations.json). **El criterio estricto de preservación del origen queda FAIL:** una prueba histórica agregó un evento sintético de auditoría a la base original. La prueba quedó aislada; no se borró ni reescribió auditoría. Véase la [desviación](reports/F3.1/preservation-deviation.md). La entrega no cumple automáticamente todos los criterios de aceptación.

**853 pruebas únicas PASS: 729 históricas y 124 nuevas** (765 Python, 27 Node y 61 Playwright). Las 48 carreras documentales están incluidas en ese corpus. Persistencia, UX-003–005, respaldo, restauración, reset y lanzadores fueron comprobados.

## 2. Aceptación F3

Se registra la aceptación con reservas suministrada por el responsable, separada de F3.1. Diez verificaciones reportadas corresponden a nueve IDs humanos únicos F3; no se trasladan a esta fase. [Acta y alcance](reports/F3.1/f3-acceptance-and-accessibility.json).

## 3. Baseline-f3

Tag anotado `baseline-f3`, objeto `f4175db4038ee11be272997837a1dc05e2246068`, apunta al cierre documental `9da3cfc4c8770a98c216343645da256f038fef83`. Candidato F3 preservado: `4b4b8265d9b95231ebe8d09699baf2514d7c0c4d`. [Manifiesto](reports/F3.1/baseline-manifest.json).

## 4. Decisiones ratificadas

DEC-063–072 y UX-003–005 autorizadas por el mandato. Se preservan DEC anteriores. [ADR-028](docs/adr/028-local-integrated-preview.md) documenta integración y custodia; [ADR-029](docs/adr/029-verified-document-export-feedback.md), exportación verificable y alternativa sin JavaScript.

## 5. Estado inicial

Directorio inicialmente limpio en `main`, HEAD `6f274006e03f3dd7d294ca7c8fffb19069286590`; cambios legítimos posteriores al cierre F3 preservados. Se inventariaron 3,010 archivos protegidos, 3,008 elementos privados históricos ampliados y 79 bases. La base original contenía 17 consultorios, cero usuarios y 59 eventos de auditoría; esa observación prevalece sobre la cifra de 56 del mandato. [Inspección](reports/F3.1/initial-inspection.json) y [PostgreSQL](reports/F3.1/database-initial-inspection.json).

## 6. Arquitectura integral

Nginx sirve Astro y remite rutas privadas a Django; PostgreSQL real y almacenamiento privado Linux por instancia. Un origen HTTP loopback explícito, una sesión institucional, autorización de servidor. No se incorporaron Celery, Redis, IA, OCR ni infraestructura de fases futuras.

## 7. Matriz de rutas

`/` y rutas institucionales públicas son estáticas; `/portal/` y `/api/v1/` conservan autorización Django; `/static/` contiene código público. Directorios privados, reportes, respaldos y secretos se rechazan. [Matriz y observaciones](reports/F3.1/integration-route-matrix.json).

## 8. Configuración del proxy

Imagen Nginx sin privilegios fijada por digest en el ADR; UID 101, capacidades retiradas, raíz de solo lectura, memoria limitada y temporales efímeros. El backend corre como UID 10001. Solo el proxy expone 8080 en 127.0.0.1. PostgreSQL conserva el puerto loopback histórico 55432. El DNS dinámico del upstream recupera el backend después de reiniciarlo sin reiniciar el sitio público.

## 9. Seguridad HTTP

39 comprobaciones HTTP reales: Host, encabezados reenviados, CSRF, cookies, caché privada, rutas sensibles, recorrido de directorios, MIME de módulos y límites de carga. [Resultados](reports/F3.1/proxy-security-validation.json). Las respuestas privadas son `no-store`; no se registran URLs privadas. La alternativa de exportación sin JavaScript usa `same-origin` solamente en esos formularios para conservar CSRF; el resto conserva la política de referencia restrictiva.

## 10. Integración del acceso público

«Médicos y propietarios» y «Acceso administrativo» llegan al mismo login. El cierre de sesión vuelve al sitio público. Se conserva la identidad provisional explícita, sin inventar logotipo ni fotografía institucional; no se publicó el sitio.

## 11. Autenticación única

Se mantienen contraseñas 12–20 ASCII, MFA administrativo, confirmación reciente para operaciones sensibles, límites y vigencias institucionales. No existe registro público ni correo real. Un cambio de rol se aplica en la siguiente interacción; el navegador no concede permisos.

## 12. Página inicial por permisos

Funciones disponibles sin enlaces repetidos, contadores del ámbito autorizado, lecturas pendientes y consultorios vinculados. Los roles múltiples unen permisos vigentes; las cuentas técnicas no obtienen negocio por administrar usuarios. [Matriz](reports/F3.1/permission-matrix.json).

## 13. Demostración persistente

Instancia activa original `821468af-17b5-48ee-9c23-5e7cb6df44ee`, conservada después de parar, arrancar, restaurar a otro destino y probar reset. Inicio no recarga fixtures, contraseñas ni permisos. [Persistencia](reports/F3.1/demo-persistence-validation.json).

## 14. Datos sintéticos

18 perfiles iniciales, incluidos médico, propietario, mantenimiento, limpieza, responsable, comité, publicación, supervisión, múltiples roles, administración, reserva, suspendido e invitación pendiente. La UI creó además un ticket con R0/R1/R2, documento publicado y una persona invitada vinculada a una titularidad. [Escenarios](reports/F3.1/demo-scenario-manifest.json).

## 15. Credenciales privadas

`show-demo-users.bat` genera un CSV privado UTF-8 BOM de 18 filas y nueve columnas, con instancia, contraseña inicial, roles iniciales, escenario, vigencia y nota de MFA. No revela semillas ni tokens. Cambios posteriores de contraseña o rol no se sustituyen por la fotografía inicial. El CSV, fixtures y claves quedan en `.cache`, fuera de Git/distribución.

## 16. UX-003

Supervisión muestra prioridades por severidad descendente: Crítica, Alta, Normal, Baja, incluidos ceros. Se conserva la etiqueta histórica `Normal` del catálogo `NORMAL`; no se renombró a «Media». [Evidencia UX](reports/F3.1/ux-corrections-validation.json).

## 17. UX-004

La exportación documental muestra procesamiento y solo confirma «Reporte Excel generado correctamente.» después de recibir los bytes, verificar respuesta, formato ZIP/XLSX y SHA-256, e iniciar la descarga. No afirma que el usuario haya guardado el archivo. Mantiene autorización, límites de tamaño, CSRF y alternativa nativa sin JavaScript.

## 18. UX-005

Cada nuevo envío válido limpia el resultado anterior, conserva filtros y evita envíos simultáneos. Errores de red, denegación, archivo truncado y recuperación se probaron con inyección controlada en navegador; las descargas normales se ejecutaron contra el servidor real. Mensajes accesibles `status`/`alert` diferenciados.

## 19. Lanzadores Windows

Inicio, parada, estado, respaldo y reset usan rutas relativas al BAT y códigos de salida. Verificados desde carpeta ajena y ruta con espacios, doble inicio/parada, operación concurrente, puerto ocupado y cancelación del reset. Bloqueo del SO sin borrados por antigüedad. [Resultados](reports/F3.1/launcher-validation.json).

## 20. Modalidad loopback

Disponible en `http://127.0.0.1:8080/`. HTTP y cookies no `Secure` se limitan explícitamente a esta modalidad; no constituyen configuración de producción ni permiso de acceso por red.

## 21. Modalidad LAN

**BLOCKED y deshabilitada**: faltan HTTPS confiable, restricción de red y prueba física. No se modificó firewall, almacén de certificados ni se ofreció HTTP privado como sustituto. [Estado](reports/F3.1/lan-security-validation.json).

## 22. Antimalware

Motor real y escaneo de vulnerabilidades OCI **BLOCKED** heredados; solo se autorizan hashes sintéticos exactos. Las pruebas de transporte simulado no validan ClamAV real. No se usó malware real ni se redujo el fallo cerrado. Datos y archivos institucionales reales siguen prohibidos.

## 23. Recursos

La guardia exige al menos 1 GiB de RAM disponible y 3 GiB libres antes de operaciones intensivas. Se conservaron los intentos bloqueados por memoria; al liberar aplicaciones se continuó. Límites OCI y tiempos acotados; Preview utiliza un trabajador. Las regresiones históricas conservan sus configuraciones y el cierre público se ejecutó con un trabajador. [Inventario y recursos](reports/F3.1/retention-inventory.json).

## 24. Recorridos integrales

Ejecutados contra la misma instancia: entrada pública, ticket con evidencia/avance/nota restringida/solución/rebotes/cierre, supervisión/Excel, preparar/aprobar/publicar/descargar/confirmar documento, invitación/activación/titularidad, perfiles y revocación. Persistencia y recuperación se comprobaron adicionalmente en navegador. [Recorridos e intentos](reports/F3.1/end-to-end-results.json).

## 25. Regresión histórica

Los 729 IDs históricos se conservan: 663 Python, 17 Node y 49 Playwright. La corrida limpia del candidato final ejecutó las 765 pruebas Python y aprobó en 1,386.99 segundos, con tres advertencias de fixtures deliberadamente inválidos. La primera corrida de 709 y las corridas específicas se conservan como intentos anteriores. Repeticiones interrumpidas no se cuentan como completas. Fallos por reutilización de auditoría, prefijo de base incorrecto y prerrequisitos de PostgreSQL detenido permanecen en los intentos. El caso histórico de respaldo conserva sus aserciones y ahora añade aislamiento del origen.

## 26. Pruebas nuevas

124 pruebas nuevas aprobadas: 102 Python, diez Node y doce Playwright. Los estados finales y cada intento están en [validations.json](reports/F3.1/validations.json). Dobles unitarios de procesos fallidos o memoria insuficiente no acreditan una falla física real. El apagado de la máquina compartida no se provocó.

## 27. Cobertura

Líneas: **93.39%**; ramas: **80.72%**; combinada: **90.44%**, sobre un directorio de medición nuevo del candidato estable. Cobertura acumulada de pytest y operaciones reales instrumentadas; sin bajar el umbral ni agregar exclusiones. Se mantienen exclusiones históricas de migraciones generadas y bootstrap/configuración indicada en `pyproject.toml`. [Detalle y procedencia](reports/F3.1/coverage-summary.json).

## 28. Concurrencia

48 casos documentales PostgreSQL conservados, con dos sesiones observadas, contención real y órdenes controlados. Se mantienen también las regresiones históricas de identidad, relaciones y tickets. No se afirma probar todos los intercalados posibles. El bloqueo operativo de lanzadores se probó por procesos separados. [Resultados](reports/F3.1/concurrency-results.json).

## 29. Accesibilidad automática

Playwright/axe WCAG 2/2.1/2.2 AA en pantallas representativas, reflujo a 320 px, foco/teclado de regresiones y mensajes de exportación. La variante con JavaScript desactivado registra axe NOT RUN y prueba funcional nativa por separado. [Capturas con SHA-256](reports/F3.1/screenshots-manifest.json). Inspección visual por Codex separada de aceptación humana.

## 30. Accesibilidad humana pendiente

20 criterios F3.1 **NOT RUN**, incluidos lector de pantalla, alto contraste, teclado real, comprensión, tacto y dispositivos físicos. [Checklist](reports/F3.1/manual-accessibility-checklist.md). Los resultados humanos F3 no se transfieren.

## 31. Rendimiento

Muestras reales de login con/sin MFA, inicio, documentos, búsqueda, tickets y exportación, además de HTTP y operaciones de ciclo de vida. Se registran tamaño de muestra, mediana, máximo, contexto y recursos. [Mediciones](reports/F3.1/performance.json). No representan capacidad productiva ni concurrencia institucional sostenida.

## 32. Respaldo

Paquete `20261209T212403Z-5b85020c`, dump, archivos, metadatos de escenario y hashes; llave en custodia local separada. El BAT produjo además otro respaldo nuevo sin sobrescribir. La mera creación del dump no se confundió con restauración funcional. [Evidencia](reports/F3.1/restore-validation.json).

## 33. Restauración

Nueva instancia `47b7c703-40b6-4c9f-870c-fc54700b5cc7`, esquema/permisos/tablas/archivos comparados y login/MFA/ticket/documento/lectura/descarga/cuenta invitada comprobados en navegador. No se restauró sobre el origen. Custodia independiente fuera de la laptop permanece NOT RUN.

## 34. Reset no destructivo

Nueva instancia `3fb2c88d-a27b-4085-bb77-2318c032bd53`, conservando original y restaurada. Preparación inválida mantuvo referencia; luego se inició la nueva y se volvió a la original. Las contraseñas, claves y archivos anteriores permanecen. El reset requiere confirmación; el inicio cotidiano no lo ejecuta.

## 35. Inventario y retención

[Inventario](reports/F3.1/retention-inventory.json) y [propuesta](reports/F3.1/retention-proposal.md), sin eliminación autorizada. No se ejecutó `down -v`, `volume rm`, `system prune` ni limpieza de evidencias fallidas. Copias, llaves y bases de intentos parciales se retienen.

## 36. Preservación histórica

3,010 archivos protegidos y 3,187 elementos privados históricos coinciden; fuentes F2/F3 y esquema original coinciden. Los 59 eventos originales coinciden byte a byte al reconstruir su hash. **FAIL estricto en base original** por el evento sintético número 60; [desviación y corrección](reports/F3.1/preservation-deviation.md). No se presenta la existencia del agregado como pérdida, ni su ausencia de daño como cumplimiento de origen idéntico. [Control](reports/F3.1/integrity-check.json).

## 37. Riesgos

Ver R93–R100 del [registro](docs/14-risk-register.md): auditoría original modificada por prueba histórica, DNS recuperable, custodia Linux/Windows, contraseñas iniciales, LAN, revisión humana, claves y recursos. Se mantienen reservas F3 de motor real, contenido institucional pendiente y falta de autorización productiva.

## 38. Desviaciones

Windows no conservó los permisos POSIX requeridos para correo privado en un bind: se adoptó volumen Linux por instancia y snapshots verificados, sin debilitar el control. Se conserva el intento fallido. La prioridad `NORMAL` mantiene la etiqueta «Normal». La base original observada tenía 59 eventos, luego 60 por el caso histórico descrito. Un reporte nuevo quedó bajo `reports/F3/runs/` antes de corregir el destino por fase y también se conserva.

## 39. Bloqueos

LAN segura, motor antimalware real y escaneo CVE OCI: BLOCKED. Revisión humana y custodia externa: NOT RUN. Aceptación estricta: pendiente de resolver documentalmente la desviación de preservación con el responsable. No se solicita borrar ni reescribir auditoría.

## 40. Estado Git

Aceptación: `0c3af133f89bca570b47a5eda4256201010701c7`. Integración y UX se separaron en commits locales; candidato funcional **`09ade543b023a6e893bad3db5126a917f672ab11`**. El cierre documental es el commit que incorpora este informe y las evidencias; su SHA completo se entrega en la respuesta final y se consulta con `git log -1 --diff-filter=A --format=%H -- results-F3.1.md`. No hay push ni tag baseline-f3.1.

## 41. Estado de servicios

Cinco contenedores del proyecto detenidos y puertos 8080, 55432, 8000, 8001 y 4321 cerrados. La máquina Podman compartida `astrogatolabs` continúa en marcha. [Cierre operativo](reports/F3.1/operations-close.json). La instancia original queda seleccionada y preparada; bases, volúmenes, llaves y respaldos permanecen.

## 42. Instrucciones de reproducción

Uso cotidiano: doble clic en [start-astronexus.bat](start-astronexus.bat), credenciales mediante [show-demo-users.bat](show-demo-users.bat), cierre con [stop-astronexus.bat](stop-astronexus.bat). No volver a preparar la demo para cada uso. [Guía completa](docs/71-preview-local-operations.md) y [guion de 20–25 minutos](outputs/F3.1/demo-guide.md).

Para pruebas Python usar una **base nueva** con prefijo `test_f3_`, `uv sync --locked` y `uv run pytest --reuse-db`; conservar cada destino. El prefijo habilita únicamente los fixtures sintéticos exactos. Las pruebas públicas/catalogales que esperan ausencia de PostgreSQL deben ejecutarse con los servicios de este proyecto detenidos. Navegadores locales en `.cache/ms-playwright`. Comandos y destinos de cada corrida están en las evidencias.

## 43. Criterios de aceptación

La funcionalidad local queda entregada para revisión. Los resultados automáticos no autorizan aceptación institucional: el criterio de preservación del origen sigue FAIL; el responsable debe evaluar expresamente la desviación, las reservas y las 20 verificaciones humanas pendientes. No se crea automáticamente un baseline ni se afirma preparación productiva.

## 44. Restricciones para fases posteriores

No iniciar F4, publicar, desplegar, cargar usuarios/datos reales, enviar correos reales, activar tareas persistentes ni introducir IA/OCR. Mantener fail-closed de archivos, permisos y auditoría de solo adición. Cualquier aceptación posterior o baseline-f3.1 requiere nueva instrucción expresa.
