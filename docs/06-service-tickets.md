# Tickets de servicio — especificación F2

Usuarios activos crean tickets; médicos/propietarios consultan propios; servicio atiende solo áreas autorizadas. Administración/comité supervisan globalmente mediante concesión específica, nunca por nombre del rol.

| Origen | Destino técnico / etiqueta | Actor y condición |
|---|---|---|
| Creación | OPEN / Abierto | Usuario activo; actor y solicitante separados si actúa en nombre de otro |
| OPEN | IN_PROGRESS / En atención | Personal del área autorizado |
| IN_PROGRESS | RESOLVED / Atendido | Responsable de área |
| RESOLVED | IN_PROGRESS / En atención | Solicitante rechaza con motivo; sin límite inicial de rebotes |
| RESOLVED | CLOSED / Cerrado | Solicitante confirma |
| RESOLVED | CLOSED / Cerrado | Proceso automático tras cinco días naturales sin respuesta |
| Estado permitido | CANCELLED / Cancelado | Permiso explícito y motivo; estados precisos pendientes |

**Propuesta temporal a ratificar:** vencimiento a la misma hora local cinco fechas naturales después de `resolved_at`, en `America/Mexico_City`; almacenar ambos instantes en UTC. No contar días hábiles. Fijar una política para horas ambiguas/inexistentes si cambian reglas de zona. El job selecciona vencidos con `now >= deadline`; solicitante puede rebotar hasta antes del cierre confirmado. Bloqueo de fila y versión optimista hacen que solo una transición gane; el perdedor recibe estado actualizado (409). Confirmar detalle de prioridad exacta en el límite con responsable antes de F2.

Rebote inicia nuevo ciclo y nuevo plazo al resolver otra vez, sin borrar evidencia. Mientras OPEN solicitante agrega evidencia; durante atención agrega respuesta solicitada, preservando original. Personal autorizado agrega bitácoras y evidencia de solución. CLOSED no se reabre: crear ticket relacionado.

Preparar transferencias, reclasificación, áreas comunes, prioridades, escalamiento, responsables, notificaciones, folio legible institucional, eventos solo de adición y creación en representación autorizada. Sin SLA contractual complejo inicial. Adjuntos privados, límites, cuarentena y advertencia de no incluir información clínica. Todos estos flujos permanecen sin implementación.


## Evolución autorizada F2

El mandato F2 ratifica la frontera estricta: aceptación/rebote solo antes del deadline; al alcanzarlo corresponde cierre automático, aunque el comando esté retrasado. Un rebote crea ciclo nuevo, mantiene folio y resolución anterior. La propuesta inicial de este documento queda precisada por DEC-033–047 y ADR-016–022.
