# Indicadores y semántica

El tablero aplica exactamente el mismo conjunto autorizado y filtrado de tickets que la consulta. Un ticket con tres ciclos cuenta una vez como ticket, tres veces como ciclo y dos como rebote. No se suman filas de transiciones como incidentes nuevos.

| Indicador | Definición |
|---|---|
| Tickets únicos | Cantidad de UUID de ticket seleccionados |
| Ciclos | Suma de R0 y rebotes de esos tickets |
| Rebotes | Suma del número del ciclo actual |
| Estados, áreas, prioridades | Distribución por valor actual del ticket |
| Sin responsable vigente | Abiertos o en atención sin asignación principal actualmente elegible |
| Cierres aceptados | Tickets cerrados con `MANUAL_ACCEPTANCE` |
| Cierres por vencimiento | Tickets cerrados con `AUTO_TIMEOUT`; no expresan satisfacción |
| Espera inicial media | Creación a primera entrada a atención, únicamente observaciones existentes |
| Primera resolución media | Creación a resolución de R0, únicamente observaciones existentes |
| Resolución definitiva media | Creación a resolución del ciclo final en tickets cerrados |
| Antigüedad pendiente media | Creación a instante de consulta en tickets no terminales |

Las duraciones son horas transcurridas. Se informa ausencia de observaciones cuando no hay denominador, sin asignar cero. El cierre tardío no altera el deadline ni la fecha de resolución. El número de rebotes no atribuye causa a una persona y no clasifica empleados.

Estos indicadores describen hechos registrados; no implementan SLA, calificación individual ni medidas de satisfacción. Las fechas de selección no recortan el historial que interviene en los ciclos del ticket seleccionado. Una medición local de rendimiento usa datos sintéticos y no certifica capacidad ni disponibilidad de producción.
