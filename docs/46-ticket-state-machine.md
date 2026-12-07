# Máquina de estados

Cada ticket inicia **Abierto**, con un folio permanente y ciclo Original (R0). Tomarlo o asignarlo inicia **En atención**. Registrar una solución explícita lo pasa a **Atendido** y establece un límite de cinco días naturales en `America/Mexico_City`. El vencimiento no equivale a satisfacción.

```mermaid
stateDiagram-v2
  [*] --> Abierto: creación
  Abierto --> En_atencion: toma o asignación
  En_atencion --> Atendido: solución explícita
  Atendido --> En_atencion: rebote antes del límite
  Atendido --> Cerrado: aceptación antes del límite
  Atendido --> Cerrado: ejecución al alcanzar el límite
  Abierto --> Cancelado: solicitante o coordinación
  En_atencion --> Cancelado: coordinación autorizada
  Atendido --> Cancelado: coordinación autorizada
  Cerrado --> [*]
  Cancelado --> [*]
```

No hay reapertura de un ticket cerrado. Una nueva incidencia crea otro ticket y puede relacionarse con el anterior. Transferir área, reclasificar prioridad, solicitar información, escribir bitácora o anexar evidencia no inventa estados. El solicitante solo cancela su ticket abierto; cancelar requiere motivo. Los estados terminales impiden nuevas modificaciones de atención. La restricción administrativa de una evidencia es un hecho separado y conserva el original.

La resolución exige que las solicitudes de información pendientes hayan sido concluidas explícitamente. Responder una solicitud no la concluye automáticamente. Un ticket vencido aún no procesado conserva la presentación Atendido con aviso de cierre pendiente, pero ya no acepta rebote ni aceptación manual.

La secuencia de transiciones es monotónica, independiente de que dos hechos compartan timestamp. Cada transición conserva actor, tipo de actor, área al ocurrir, ciclo, motivo y correlación. Las operaciones automáticas identifican al sistema y no atribuyen satisfacción al solicitante.
