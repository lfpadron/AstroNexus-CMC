# Ciclos, rebotes y cronología

R0 y cada Rn son filas independientes de `TicketCycle`, enlazadas al mismo UUID y folio del ticket. El rebote conserva resolución y límite anteriores, marca ese ciclo Rebotado y crea el siguiente con motivo, actor y área actuales. No existe un límite estructural de rebotes ni columnas adicionales por Rn. Se prueban veinte rebotes.

Un ciclo conserva inicio, primera entrada a atención, resolución, límite, fin, cierre o cancelación. El cierre definitivo aparece únicamente en el ciclo final. Los ciclos previos no reciben retrospectivamente el timestamp ni el tipo de cierre final. Un ciclo terminado es inmutable.

Las transferencias conservan estado y ciclo, registran áreas anterior/receptora y motivo, y terminan la asignación principal anterior. El área receptora debe tener personal elegible para una nueva toma; si nadie está asignado, el ticket aparece en su cola. Una asignación que ya perdió vigencia no bloquea la nueva toma. Los cambios de responsable se agregan al historial.

Los timestamps son UTC en almacenamiento. El límite se calcula sumando cinco días al instante local de resolución y convirtiendo de nuevo a UTC. La comparación es estricta para aceptar/rebotar (`ahora < límite`) y no estricta para cerrar automáticamente (`ahora >= límite`). Si el proceso corre tarde, conserva el límite original y registra el instante real de ejecución. Las pruebas usan relojes de aplicación controlados, sin cambiar el reloj del equipo.

La coherencia diferida de PostgreSQL comprueba el número de ciclos, un único ciclo activo, continuidad Rn, estado materializado, última transición, fechas de cada hecho y área final actual. Las restricciones se verifican al finalizar la transacción, permitiendo que el comando inserte sus filas relacionadas de forma atómica.
