# Validaciones y límites de F2

Las evidencias son acumulativas. Cada ejecución conserva su resultado original, incluidos fallos; una corrección se valida en otra ejecución. `reports/F2/validations.json` enlaza criterios, pruebas, comandos y resultados observados. Las matrices de permisos, concurrencia, archivos, Excel, rendimiento y restauración contienen evidencia ejecutada, no sustitutos documentales.

La cobertura de líneas utiliza la metodología histórica del proyecto; la de ramas se informa aparte y no se presenta como equivalente. Se excluyen dependencias instaladas, cachés, archivos generados, migraciones declarativas y configuración según `pyproject.toml`. No se reducen reglas para aprobar.

Las carreras usan dos conexiones PostgreSQL, observación del bloqueo real y ambos órdenes de adquisición. Las pruebas temporales cubren frontera exacta del deadline, cierre tardío, año local del folio, timestamps coincidentes y vigencias. Las pruebas de almacenamiento distinguen rollback previo a commit de fallo de respuesta tras commit real e inspección desde otra conexión.

El ejemplo Excel se reabre y se revisa visualmente. Axe, teclado automatizado, emulación de 320 px, texto al 200% y movimiento reducido aportan evidencia técnica; no sustituyen lector de pantalla, tacto, comprensión ni aceptación humana. Los quince criterios humanos F2 permanecen `NOT RUN` hasta revisión expresa del responsable. La aceptación humana F1.3 conserva las reservas registradas en su manifiesto.

La demostración reutiliza por copia la base sintética F1.3 y añade 500 tickets. Sus periodos sintéticos de membresía, rol y personal se ajustan únicamente en la copia para construir historia de catorce días. La fuente no se modifica. Las cifras de rendimiento dependen de hardware, volumen, concurrencia local y calentamiento de cachés; no certifican producción.

Reservas productivas: antimalware real, custodia independiente, retención aprobada, restauración fuera de este equipo, Docker/Ubuntu independiente, scanner OCI, pruebas humanas de accesibilidad, carga y disponibilidad. F2 permite revisión local del candidato; F3 y `baseline-f2` requieren autorización posterior.

También permanecen pendientes HTTPS/HSTS efectivos, cookies seguras y DEBUG desactivado en infraestructura productiva, aviso de privacidad definitivo, canales oficiales de emergencia, catálogo oficial de áreas, programación operativa del cierre automático y correo productivo. La configuración o la simulación local no verifican esos despliegues.

## Resultado ejecutado del candidato

La última regresión completa aprobó 410 pruebas Python en PostgreSQL, 17 Node y 41 Playwright únicos: 468 casos, incluyendo los 328 históricos. Cobertura: 94.66% de líneas, 81.95% de ramas y 91.72% combinada; se mantuvo la puerta de 90%. Las 48 carreras nuevas corresponden a 24 escenarios en ambos órdenes de adquisición con bloqueo observado.

La copia de 500 tickets generó 670 ciclos y 1887 transiciones. En otra copia, la prueba opcional de 5000 tickets completó tres rondas: bandeja mediana 0.158 s, indicadores 3.722 s y exportación 24.728 s (máximo 26.821 s, pico RSS del proceso 384.57 MiB). Los 57 SQL de la exportación no eliminan el costo de construir y serializar el historial ni el bloqueo institucional durante la operación. No se certifica capacidad productiva.

La comparación histórica conserva 1177 huellas, incluidas 35 migraciones. La base original mantiene todas sus tablas de negocio y las 54 filas previas de auditoría; la prueba histórica `test_SEC_008_runtime_privileges_and_BAK_001_004_restore` añadió dos eventos `foundation.checked` en sus dos ejecuciones. No se eliminan esos eventos ni se afirma que la base completa sea idéntica byte a byte. Las demostraciones F2 y las mediciones usan copias sintéticas.
