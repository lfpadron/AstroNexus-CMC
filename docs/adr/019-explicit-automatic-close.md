# ADR-019 — Cierre automático por comando acotado

Estado: adoptado para F2, DEC-039.

El cierre al vencer debe ser seguro e idempotente sin introducir infraestructura de fases posteriores.

Se implementa un comando con simulación y aplicación confirmada, límite de lote y ámbito opcional. Cada ticket se vuelve a validar bajo bloqueo; el tipo `AUTO_TIMEOUT` distingue vencimiento de aceptación. No se instala scheduler ni se cambia el reloj del sistema.

Consecuencia: el operador debe ejecutar el comando; un deadline alcanzado puede permanecer pendiente de procesamiento. La interfaz bloquea aceptación y rebote al límite aunque el trabajo se ejecute después. El timestamp real de cierre y el deadline original permanecen distintos. Una programación futura exige autorización operativa separada.
