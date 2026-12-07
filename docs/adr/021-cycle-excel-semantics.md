# ADR-021 — Excel por ciclos con historia completa

Estado: adoptado, ampliación expresa DEC-044.

Los análisis deben distinguir la incidencia permanente de sus rebotes y conservar tiempos de todas las transiciones.

Los filtros seleccionan tickets únicos; el archivo incluye todos los ciclos y transiciones de cada seleccionado. Incidentes y rebotes usa una fila por ciclo; Transiciones usa una fila por cambio; Parámetros documenta selección, ámbito, tiempos y conteos. La generación reutiliza openpyxl, motor Python de intercambio ya presente. Textos son celdas literales y fechas locales son tipos Excel.

Consecuencia: un rango de selección puede contener filas históricas fuera de ese rango, de forma deliberada y explicada. No hay nuevas columnas por Rn, ni reimportación. Las notas internas requieren autorización aparte. Los límites de tickets/filas/tamaño se rechazan explícitamente; no se entrega un resultado truncado.
