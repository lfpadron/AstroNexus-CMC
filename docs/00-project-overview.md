# Línea base del proyecto

**Aprobado:** AstroNexus CMC, desarrollado por Astrogato Labs, primera implementación para Capital Medical Center, torre de aproximadamente 250 consultorios de consulta externa en Ciudad de México. La plataforma gestiona operación, comunicación, servicios y memoria institucional, preservada frente a cambios de comité, administración, proveedores, propietarios y ocupantes. Deberá evolucionar a AstroNexus sin reescribir sus fundamentos.

Usuarios: médicos propietarios y ocupantes, propietarios no médicos, personas morales mediante representantes, administración, servicios y comité. Una persona puede tener varias condiciones simultáneas.

**Autorizado ahora:** F0.2A (línea base Git local) y F0.2B (portal institucional Astro), sobre F0.0/F0.1 aceptadas con reservas. Publicación y F1.1 requieren autorización adicional. **Fuera de alcance permanente:** almacenamiento intencional de expedientes, diagnósticos, prescripciones, estudios e historias clínicas de pacientes. Adjuntos accidentales se consideran un riesgo, no un caso de uso.

## Convenciones de estado

| Estado | Significado |
|---|---|
| Aprobado | Regla del mandato, no implica código |
| Propuesto | Diseño sujeto a ratificación |
| Pendiente | Falta definición, recurso o ejecución |
| Implementado | Existe código verificable |
| Validado | Existe prueba ejecutada y evidencia identificada |
| Fuera de alcance | No se implementa en esta ejecución |

El estado efectivo actual se consulta en `results-F0.2.md` y `reports/F0.2/validations.json`; `reports/validations.json` sigue siendo evidencia histórica F0.1. Los documentos de módulos futuros son especificaciones, no funcionalidades disponibles.

Entrega por cortes utilizables y verificables; evitar microservicios, arquitectura distribuida innecesaria y deuda deliberada. Fecha de esta línea base: 4 de diciembre de 2026, México.

## Entrega F1.1

La fase autorizada amplía el catálogo inmobiliario, Excel y preparación de contrato/API. No incorpora identidad F1.2 ni operación productiva. Documentación 25–30, ADR-006…009 y `results-F1.1.md`.
