# ADR-029 — Confirmación verificable de exportación y alternativa sin JavaScript

Estado: implementación F3.1 en validación; corresponde a UX-004 y UX-005.

La exportación mantiene su autorización, reautorización final, límites y contenido Excel. La respuesta adjunta un SHA-256 del contenido entregado. La interacción específica de exportación exige respuesta correcta del mismo origen, tipo XLSX, disposición de descarga, cuerpo completo acotado a 25 MiB, directorio ZIP con componentes OOXML y digest coincidente. Solo después inicia la descarga y anuncia «Reporte Excel generado correctamente». Esto verifica la entrega de bytes a la página; no afirma que la persona guardó, abrió o comprendió el archivo.

Cada envío válido limpia su resultado anterior, anuncia procesamiento y deshabilita el control mientras está pendiente. No permite superposición ni respuestas anteriores que sustituyan un resultado posterior. Errores HTTP, sesión revocada, archivo inválido, desconexión, límite o aborto conservan filtros y recuperan el control. Los objetos temporales y lectores se liberan; la espera se limita a 45 segundos. El aviso preventivo permanece separado del resultado dinámico, anunciado por status/alert sin mover el foco.

La alternativa explícita `?native=1`, exclusivamente en las dos rutas de exportación documental, permite POST nativo sin JavaScript. Utiliza Referrer-Policy `same-origin`, mantiene CSRF y rechazo de origen externo o nulo y no incluye credenciales en la URL. Esta excepción técnica acotada complementa ADR-012; el resto del portal conserva `no-referrer`. El modo nativo entrega el archivo pero no muestra una confirmación dinámica que no pueda verificar. No modifica el libro ni crea una API de descarga pública.

UX-003 invierte únicamente el orden del catálogo existente en Supervisión: CRITICAL, HIGH, NORMAL, LOW. Conserva códigos, conteos, filtros y etiquetas aprobadas. El código NORMAL sigue mostrado como «Normal», equivalente al nivel medio mencionado por el responsable; no se renombra el catálogo ni se cambia su semántica.
