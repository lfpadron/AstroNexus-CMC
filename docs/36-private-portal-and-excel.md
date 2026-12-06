# Portal privado, API y catálogo web

El sitio público Astro sigue siendo estático e independiente. Su configuración institucional conserva enlaces HTTPS o relativos. Para revisión local puede usarse PORTAL_LOCAL_URL=http://127.0.0.1:8000/portal/login/ durante el build DEMO; se rechaza en PUBLICATION y no admite destinos externos, credenciales ni parámetros. Esto no modifica el gate de publicación ni publica la aplicación.

Django sirve `/portal/`, con acceso mediante invitación, perfil/contactos/especialidades, sesiones, MFA, personas, invitaciones, roles, nombramientos, periodos, empresas, áreas, personal, inmuebles y auditoría. No existe panel Django para usuarios finales. Menús y servicios consultan permisos. Seleccionar un ámbito muestra edificios/áreas de la institución; administrar personal sin permiso de ver personas no revela correos en selectores.

Las rutas `/api/v1/real-estate/` habilitan exclusivamente lectura con sesión y permiso definitivo real_estate.view. Los cinco niveles filtran institución y ámbito; UUID ajeno devuelve 404 y filtros ajenos no amplían resultados. Las operaciones no habilitadas siguen denegadas y la política global REST continúa DenyAll. No hay JWT ni autenticación provisional.

Las altas y cambios web reutilizan servicios F1.1 bajo una capacidad autorizada y transacción. Renombrar, mover y cambiar estado son operaciones explícitas; los UUID no cambian. La auditoría agrega actor, institución, correlación y canal sin copiar descripciones ni archivos. La exportación queda limitada al edificio autorizado y se audita.

Excel: carga de un archivo .xlsx hasta 5 MiB, validación de estructura y seguridad F1.1, plan del servidor y revisión antes de aplicar. La carga se cifra en un nombre UUID privado, ligado a usuario, institución, edificio, hash del archivo, plan y contexto. Vence a los treinta minutos. La vista presenta diferencias anteriores/posteriores escapadas y errores; no inserta descripciones en el JSON del plan. Si cambia el catálogo, la vista y la aplicación rechazan la revisión. Aplicar vuelve a validar y consume el recibo una vez dentro de la misma transacción. No hay importaciones parciales.

`purge_expired_imports` enumera por defecto cargas vencidas sin cambiarlas. --apply --confirm elimina únicamente archivos UUID de recibos vencidos, comprueba confinamiento y enlaces simbólicos, y conserva recibos, auditoría, respaldos y reportes. Su eliminación se probó solo sobre archivos temporales sintéticos de pruebas; no se ejecutó limpieza de artefactos históricos. Los archivos de trabajo descifrados existen únicamente durante la operación y se retiran al finalizar.

Interfaz es-MX, HTML semántico, foco, salto, etiquetas, resumen de errores, controles mostrar/ocultar, alternativas al QR, calendario tabular, reflujo y movimiento reducido. Los tokens CSS están centralizados en portal.css y no se inventó logotipo CMC. Axe y Playwright son evidencia automática; la lista humana F1.2 permanece pendiente.
