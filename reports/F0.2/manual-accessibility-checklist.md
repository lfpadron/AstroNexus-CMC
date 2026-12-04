# Revisión humana de accesibilidad — portal F0.2

Se trasladan las seis verificaciones pendientes de F0.1. Estado inicial de todas: **NOT RUN**. Una persona debe registrar navegador, sistema/dispositivo, fecha, nombre del evaluador y observaciones; las capturas y pruebas automatizadas no completan esta hoja.

Preparación común: iniciar el portal con los comandos del README y abrir <http://127.0.0.1:4321/>. Revisar inicio, acceso, privacidad y `/ruta-inexistente/`. Registrar PASS solo si todos los pasos de esa comprobación satisfacen su criterio; de lo contrario FAIL con ruta y reproducción. No cambiar resultados históricos.

## MAN-A11Y-001 — Teclado integral

- Preparación: mouse apartado, zoom 100%, iniciar desde barra de dirección.
- Pasos: Tab al enlace de salto y Enter; recorrer CTA, acceso administrativo, resumen desplegable y privacidad; abrir/cerrar details con Enter y Espacio; volver con Shift+Tab; recorrer logo y navegación desde el inicio; abrir las cuatro rutas y regresar sin mouse.
- Resultado esperado: foco visible y orden coherente, salto al main, todos los enlaces activables, sin atrapamiento ni elementos ocultando el foco.
- Aprobación: completar toda la navegación usando solo teclado, sin pérdida de contexto.
- Estado: NOT RUN. Evaluador/fecha/entorno: ______. Observaciones: ______.

## MAN-A11Y-002 — NVDA u otro lector

- Preparación: activar lector de pantalla real; registrar versión y navegador.
- Pasos: leer título e idioma; recorrer landmarks y headings; listar enlaces; activar salto y accesos; escuchar el estado de details cerrado/abierto, texto de recursos pendientes, privacidad y error 404.
- Resultado esperado: nombres comprensibles, un h1 por página, jerarquía lógica, lectura en español y marcadores descritos como provisionales; no promesas falsas de autenticación ni aviso legal aprobado.
- Aprobación: una persona puede identificar propósito, ubicación y acciones sin depender de imagen/color.
- Estado: NOT RUN. Evaluador/fecha/entorno: ______. Observaciones: ______.

## MAN-A11Y-003 — Texto y zoom

- Preparación: escritorio a 100%; registrar dimensiones; usar funciones reales del navegador.
- Pasos: ampliar texto al 200% cuando esté disponible y, por separado, zoom al 200%; leer las cuatro rutas y activar todos los enlaces; devolver a 100% y comparar contenido. Revisar especialmente CTA, nombre, resumen y pie.
- Resultado esperado: contenido completo, controles operables y foco visible; sin solapamientos ni texto recortado. Examinar divisiones de palabras en pantallas estrechas.
- Aprobación: todas las tareas siguen siendo legibles y utilizables con ampliación.
- Estado: NOT RUN. Evaluador/fecha/entorno: ______. Observaciones: ______.

## MAN-A11Y-004 — Reflujo y orientación

- Preparación: viewport de 320 CSS px y un dispositivo que pueda girarse.
- Pasos: recorrer las cuatro rutas en vertical; girar a horizontal; comprobar navegación, foto/marcador, contacto y pie; volver a vertical sin perder funcionalidad.
- Resultado esperado: sin scroll horizontal de página, ningún control desaparece, sin bloqueo de orientación ni recortes.
- Aprobación: lectura y navegación completas en ambas orientaciones.
- Estado: NOT RUN. Evaluador/fecha/entorno: ______. Observaciones: ______.

## MAN-A11Y-005 — Contraste y estados

- Preparación: pantalla habitual y modo de alto contraste del sistema; herramienta de medición de contraste si está disponible.
- Pasos: revisar texto normal/grande, botones y enlaces en reposo, hover y foco; comprobar details; contrastar aviso DEMO, leyendas y pie; repetir con alto contraste.
- Resultado esperado: texto normal ≥4.5:1, grande ≥3:1 y componentes/indicadores aplicables ≥3:1; la información no depende solo del color.
- Aprobación: mediciones aplicables y evaluación visual humana satisfactorias en todos los estados; registrar herramienta y pares medidos.
- Estado: NOT RUN. Evaluador/fecha/entorno: ______. Observaciones: ______.

## MAN-A11Y-006 — Táctil real

- Preparación: teléfono/tableta real con copia local autorizada del build; no exponer automáticamente el host de desarrollo a internet. Si hace falta habilitar acceso desde otro equipo, acordar primero una red local controlada.
- Pasos: tocar CTA y acceso administrativo, volver, abrir detalles y privacidad; desplazarse, girar y usar zoom por gesto; probar con una mano y observar pulsaciones equivocadas.
- Resultado esperado: objetivos cómodos (objetivo 44×44 CSS px), sin acciones dependientes de hover, sin bloquear zoom ni superponer controles.
- Aprobación: tareas completadas por una persona sin dificultad relevante ni activaciones accidentales recurrentes.
- Estado: NOT RUN. Evaluador/fecha/dispositivo: ______. Observaciones: ______.

Revisión solicitada al responsable del proyecto antes de considerar publicación o conformidad completa. Los pendientes no impiden demostrar localmente el portal, pero mantienen el estado general WARNING.
