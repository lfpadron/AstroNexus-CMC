# ADR-016 — Ticket permanente y ciclos independientes

Estado: adoptado para el candidato local F2, bajo DEC-039 y ampliación DEC-044.

Un rebote es una nueva etapa de atención del mismo incidente. Duplicar tickets o agregar columnas Rn perdería continuidad y exigiría cambios de esquema.

Se conserva un único UUID/folio de ticket y se agrega una fila de ciclo enlazada a la anterior. Cada ciclo conserva sus hechos temporales y resultado. Las transiciones tienen secuencia independiente y se validan con restricciones diferidas. Los estados terminales no se reabren.

Consecuencia: consultas y exportaciones distinguen tickets, ciclos y rebotes. El historial crece sin límite estructural; las exportaciones y respuestas tienen límites explícitos para proteger memoria. Las pruebas incluyen veinte rebotes y ausencia de cierre retrospectivo en ciclos previos.
