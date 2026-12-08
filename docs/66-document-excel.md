# Exportación de trazabilidad documental

La exportación privada distingue facultad agregada y nominal. Supervisión nominal no procede del rol técnico ni del comité por sí solos. Se revalidan audiencia, estado y facultades antes de recopilar datos y antes de entregar el archivo generado. Si el ámbito cambió durante la generación, se rechaza la entrega.

El libro tiene cinco hojas: resumen por versión, usuarios, eventos, relaciones inmobiliarias históricas y metadatos. Las hojas nominales solo incluyen datos cuando hay facultad expresa. Las relaciones se presentan separadas para no multiplicar personas o eventos al contar consultorios. Una persona puede tener varias filas de relaciones y una sola confirmación por versión.

Filtros: categoría, documento, versión, persona autorizada, consultorio, torre, piso, periodo documental, intervalo de eventos, estado de confirmación y tipo de evento. La fecha de corte determina la audiencia y los pendientes actuales. Los intervalos de fechas de eventos usan días de Ciudad de México; no cambian retroactivamente la fotografía de las relaciones. La población histórica conserva consultas o confirmaciones de personas que después dejaron la audiencia.

Las fechas locales se escriben como valores de fecha de Excel, con referencias UTC en metadatos. Se mantienen encabezados, filtros, congelación C2 y formato compartido de interoperabilidad. Los textos se fuerzan como literales para evitar que nombres, títulos o referencias se conviertan en fórmulas. No se agregan macros, conexiones externas ni fórmulas de cálculo de cumplimiento.

Límites: 500 versiones, 50,000 filas, 25 MiB y 30 segundos. Superarlos produce rechazo con indicación de acotar filtros; no se entrega un reporte truncado. Una exportación vacía se rechaza. AstroTrace conserva el hash del archivo, plan y filtros normalizados en objetos acotados; no almacena nombres ni contenido del libro.

Los ejemplos en `outputs/F3/runs/` son sintéticos. La verificación automática de estructura y fórmulas no reemplaza la revisión humana de su interpretación, manejo con lector de pantalla o custodia del receptor. Ningún porcentaje constituye una certificación de comprensión o cumplimiento jurídico.
