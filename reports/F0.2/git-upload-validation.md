# Adaptación de subir_repo.bat — AstroNexus CMC

Fecha: 4 de diciembre de 2026, America/Mexico_City. Alcance: adaptar el lanzador
proporcionado para `https://github.com/lfpadron/AstroNexus-CMC.git`, sin publicar,
desplegar ni iniciar otra fase. Resultado de la validación local: **PASS**.

## Cambios y trazabilidad

- Nuevo `subir_repo.bat` en la raíz de AstroNexus CMC. El archivo de referencia
  permanece intacto; no se inspeccionó otro contenido de su proyecto.
- Destino fijo, textos y variables propios de CMC; modos `help`, `check`,
  `diff-only`, `push`, `diff` y menú interactivo conservados.
- Exclusiones adaptadas a Python, Astro, PostgreSQL y las rutas locales de F0.2.
  La plantilla pública `.env.example` de la raíz tiene una excepción explícita.
  No se excluyen las evidencias institucionales versionables de `reports/`.
- Los modos locales preparan el índice; la prueba contra el proyecto real usó
  índice y objetos aislados en `.cache/`, conservando el índice original.
- Los modos de subida exigen repositorio local existente, verifican el destino
  y la historia pendiente, y revisan de nuevo tras el commit. No inicializan ni
  reescriben la línea base, no fuerzan el push y no envían etiquetas.
- Parches temporales con nombre AstroNexus CMC y timestamp UTC. No se reproducen
  contenidos de archivos ni direcciones de remotos rechazados en este informe.
- README actualizado con uso, efectos y límites. No hay cambio arquitectónico
  ni nueva decisión ADR; se mantienen roadmap, reservas y riesgos de F0.2.

## Validaciones ejecutadas

Los comandos, estados, timestamp UTC y SHA-256 del lanzador están en
[git-upload-validation.json](git-upload-validation.json). Las pruebas negativas
se ejecutaron en un repositorio sintético dentro de `.cache/`, con una ruta que
contiene espacios. Sus commits de prueba no pertenecen al historial de CMC.

| ID | Estado | Comando o comprobación | Evidencia |
|---|---|---|---|
| BAT-001 | PASS | `subir_repo.bat check`, con índice y objetos aislados | Código 0 sobre el proyecto real, sin red |
| BAT-002 | PASS | `git ls-files --cached`, índice aislado | `.env.example` y lanzador incluidos; `.env` ausente |
| BAT-003 | PASS | `subir_repo.bat check`, fixture sintético | Cinco archivos permitidos; 15 rutas privadas o generadas excluidas |
| BAT-004 | PASS | `subir_repo.bat diff-only`, fixture sintético | Parche temporal generado con nombre CMC y fecha UTC |
| BAT-005 | PASS | `git add -f .env` y `subir_repo.bat check`, fixture | Archivo previamente preparado rechazado, código 1 |
| BAT-006 | PASS | `subir_repo.bat check`, marcador de clave inválida sintética | Rechazo sin mostrar contenido, código 1 |
| BAT-007 | PASS | `subir_repo.bat check`, fixture con `.env` agregado y eliminado en commits | Archivo privado histórico rechazado, código 1 |
| BAT-008 | PASS | `subir_repo.bat push`, fixture con otro `origin` | Rechazo antes de fetch, commit o push, código 1 |
| BAT-009 | PASS | `subir_repo.bat invalid-mode` | Modo desconocido rechazado, código 1 |
| BAT-010 | PASS | SHA-256, `git rev-parse HEAD`, `git remote` | Índice, HEAD, original y evidencias históricas intactos; sin remoto real |
| BAT-011 | PASS | Parser PowerShell y `subir_repo.bat help` | Sintaxis válida; ayuda ejecutada por Windows PowerShell con destino CMC |
| BAT-012 | PASS | `git diff --check`; revisión de nombres y codificación | Sin errores de espacios; sin identificadores del proyecto de origen; UTF-8 válido |
| BAT-013 | NOT RUN | Fetch, commit y push reales a GitHub | Fuera del pedido de adaptar el archivo; no se verificaron autenticación ni permisos remotos |
| BAT-014 | NOT RUN | uv sync, pytest, Ruff, mypy, checks Django/migraciones, build Astro, Compose, Playwright/axe y auditorías de dependencias | Cambio limitado al lanzador y su documentación; no se reejecutó la batería de la aplicación ni se renovaron sus resultados históricos |

El primer intento BAT-001 terminó en FAIL: Git rechazó exclusiones con prefijo
literal que coincidían con rutas ignoradas. Se ajustaron a globs recursivos y se
repitió la validación real y sintética; el intento queda registrado en el JSON.
Durante el diagnóstico también se corrigió la limpieza de variables Git del
entorno temporal de pruebas, sin modificar el entorno permanente.

## Límites

Las comprobaciones por nombres, tamaño y marcadores de clave privada no son un
escáner completo de secretos ni una revisión del contenido institucional. La
excepción de `.env.example` presupone una plantilla sin valores privados. Un
parche puede incluir contenido sensible no detectado: revisar antes de compartir.

La prueba de rechazo de `push` es una validación negativa local; no demuestra una
publicación exitosa. GitHub, credenciales, conectividad, hooks y reglas remotas no
se validaron. El usuario debe autorizar expresamente cualquier subida. La
publicación institucional conserva los requisitos de `docs/16-delivery-roadmap.md`.
