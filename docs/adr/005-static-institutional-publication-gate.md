# ADR-005 — Portal estático y preparación para publicación

Fecha: 2026-12-04. Estado: adoptada para implementación local de F0.2; no es aprobación institucional para publicar.

## Contexto

Existe Astro estático y configuración institucional compartida. Faltan recursos oficiales y contenido aprobado. El portal debe demostrarse sin backend, sin datos inventados y sin anticipar funciones privadas.

## Decisión

Ampliar el JSON raíz con esquema validable, cuatro estados de datos y modos DEMO/PUBLICATION. Validar antes de construir; mantener plantillas HTML semánticas, componentes simples y tokens configurables. No agregar paquetes ni SSR. Aislar fixtures sintéticos de configuración/recursos/salida durante pruebas. Mantener el servidor estático local y añadir manejo correcto de 404 sin cambiar las redes ni privilegios Compose.

## Consecuencias y límites

DEMO funciona con marcadores y noindex; PUBLICATION rechaza requisitos incompletos. La validación no certifica la autenticidad de una aprobación ni realiza despliegue. Un futuro servidor de producción y revisión humana siguen pendientes. El validador soporta solo el subconjunto utilizado del esquema y falla ante palabras clave no implementadas. No hay CMS ni multitenencia operativa.

Evidencia: 13 pruebas Node, 21 Playwright acumuladas, cinco pruebas HTTP Python nuevas, build Windows y build Linux/Podman; resultados en `reports/F0.2/`.
