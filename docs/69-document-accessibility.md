# Accesibilidad documental

Objetivo WCAG 2.2 AA. Portal en español de México, títulos y regiones semánticas, salto al contenido, foco visible, etiquetas asociadas, errores enlazados a campos, formularios con confirmación expresa, historial `<details>/<summary>`, reflujo y movimiento reducido. Las acciones privadas están disponibles mediante teclado y botones POST; no dependen exclusivamente de iconos o color.

El lector recibe información diferente para vigente, sustituido, revocado, vencido, programado y restringido. Periodo documental, fecha de publicación y vigencia se muestran separados. Consulta, descarga y confirmación tienen acciones y efectos distintos. La previsualización de un borrador explica que no registra lectura publicada.

Las pruebas automáticas combinan Playwright, axe, teclado programado, 320 CSS px, ampliación de texto y colores forzados. Las capturas se inspeccionan visualmente y conservan un manifiesto. Estas verificaciones no sustituyen interacción táctil física, lector de pantalla, zoom real ni evaluación de comprensión con personas.

Los 18 casos humanos de `reports/F3/manual-accessibility-checklist.md` permanecen NOT RUN hasta recibir evidencia real con responsable, dispositivo, fecha y observaciones. La aceptación F2 conserva su propio alcance; no se transfiere a F3.

Aceptar un PDF estructuralmente seguro no prueba que tenga etiquetas, orden de lectura, contraste, texto alternativo o acceso por lector de pantalla. NO_TEXT informa ausencia de texto extraíble; no se ejecuta OCR. Los responsables deben proporcionar documentos accesibles y una alternativa institucional adecuada. La aplicación no transforma una confirmación de lectura en una certificación de comprensión.
