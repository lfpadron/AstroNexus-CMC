# ADR-012 — Recibos privados y envío de formularios sensibles

Estado: implementado para DEC-020/023; decisión técnica dentro del alcance autorizado.

Excel utiliza recibos cifrados del servidor con TTL y vínculo de actor/ámbito/archivo/plan/contexto, reutilizando F1.1. Se rechaza mostrar o aplicar un plan cuyo catálogo haya cambiado. Los temporales se confinan por UUID y nunca se exponen públicamente.

Se conserva no-referrer en páginas sensibles. Debido a que Chromium serializa Origin null en POST nativo bajo esa política, el portal usa fetch modo cors hacia el mismo origen con CSRF y credenciales same-origin, y renderiza HTML generado por Django. No se agrega HTMX ni otra dependencia. CSP impide destinos externos; no se admiten Origin null ni comodines de confianza. Consecuencia: JavaScript es necesario para enviar formularios, con aviso noscript y pruebas de teclado, errores, descargas, origen y ausencia de Referer. Se documenta en 33 la referencia normativa.
