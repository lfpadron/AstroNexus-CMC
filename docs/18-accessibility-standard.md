# Estándar de accesibilidad

Objetivo WCAG 2.2 AA verificable por funcionalidad. Usuarios con discapacidad visual, auditiva, motriz, cognitiva/neurodivergencias y baja experiencia tecnológica. Diseño sobrio, consistente, predecible y responsivo, sin audio automático ni animación innecesaria.

Tokens en `frontend/public-site/src/styles/tokens.css`; marca provisional en `brand.css`; institución en JSON. Colores de texto/fondo/semánticos/foco, tipografía de sistema, escala de espacios, bordes, radios, estados hover y tamaño mínimo de 44px. Al cambiar la marca se debe repetir contraste; no hay logo oficial inventado.

Demo: landmarks nativos, un h1, títulos ordenados, enlace de salto, foco visible, links con nombres claros, disclosure nativo, idioma es-MX, wrap a 320px, ampliación de texto, reduced-motion. No requiere ARIA salvo nombres de regiones/navegación. No hay formularios de negocio aún.

Para futuros formularios: label explícito, ayuda/error asociado con `aria-describedby`, resumen de errores y foco apropiado, mensajes comprensibles que no dependan del color, `autocomplete`, pegar credenciales y gestores permitidos, sin límites de tiempo innecesarios. Cambios HTMX comunicarán estado con región viva y conservarán foco. Interactivos táctiles preferentemente ≥44×44 CSS px.

## Checklist manual por completar y registrar

| Verificación | Procedimiento | Estado humano F0.1 |
|---|---|---|
| Teclado | Tab/Shift+Tab, Enter/Espacio, salto, orden/foco, sin trampa/ocultación | NOT RUN; hay cobertura automatizada parcial |
| Lector de pantalla | NVDA/Firefox o equivalente, títulos/landmarks/nombres/estados | NOT RUN |
| Texto 200% | Zoom/texto navegador, legibilidad y controles completos | NOT RUN humano; automatizada parcial |
| Reflujo | 320 CSS px y orientación, sin scroll horizontal salvo excepción | NOT RUN humano; automatizada |
| Contraste | Revisar texto/componentes/foco y estados con herramientas | NOT RUN humano; axe cubre lo detectable |
| Táctil | Dispositivo real, precisión, tamaño y separación | NOT RUN |
| Errores | Comprensión, asociación, foco y recuperación | NOT APPLICABLE en demo sin formulario |

Playwright usa Chromium real y axe-core WCAG2/2.1/2.2 AA, teclado y viewport/texto. Screenshots en reports. No equivale a evaluación manual completa, prueba con usuarios ni declaración de conformidad WCAG integral. No marcar checklist como ejecutado a partir de un script.

## Evidencia F1.1 y complemento F0.2

Las seis revisiones humanas F0.2 se registran como PASS reportado por el propietario en `reports/F1.1/f02-acceptance-and-accessibility.json`, sin inventar detalles faltantes ni modificar el informe anterior. La interfaz nueva tiene Playwright/axe propios y checklist humano independiente NOT RUN; ver documento 30.


## Avance F1.2 — 6 de diciembre de 2026

El portal F1.2 añade autenticación, MFA y formularios administrativos. Playwright/axe y revisión visual asistida se reportan por separado de las comprobaciones humanas pendientes; véase reports/F1.2/manual-accessibility-checklist.md.
