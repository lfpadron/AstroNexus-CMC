# ADR-011 — Capacidad temporal y continuidad administrativa

Estado: implementado para DEC-021.

PostgreSQL verifica cuatro nombramientos, tres habilitaciones y cobertura mínima en el instante de la sentencia y cada frontera futura. Restricciones diferidas permiten suplencia/regreso atómicos. El estado protegido no se puede desactivar. La sesión no cuenta como habilitación. Se conservan filas y auditoría, con actor e institución validados; emergencia técnica separada y sin permiso de operación sobre su historial. Consecuencia: la última cobertura no puede cancelarse sin relevo válido y los operadores privilegiados siguen requiriendo custodia independiente.
