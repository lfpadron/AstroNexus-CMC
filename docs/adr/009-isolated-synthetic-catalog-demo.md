# ADR-009 — Demostración sin acceso al catálogo operativo

Estado: aceptada para F1.1 por DEC-016, 2026-12-04.

Decisión: Django Templates con proveedor sintético determinista, sin ORM, en una ruta local separada. La API operativa conserva DenyAll para usuarios anónimos y autenticados, sin excepción DEBUG. Astro permanece estático y no enlaza al catálogo privado.

Se descartan token de desarrollo, usuario predeterminado, autorización provisional y una vista pública que consulte datos operativos. Consecuencia: la demostración no prueba autorización de negocio de F1.2; permite validar consulta y accesibilidad sin crear esa dependencia. Evidencia: RE-API-007…010, RE-UI-001…019 y ejecución con base detenida.
