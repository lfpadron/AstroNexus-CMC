# Demostración y accesibilidad F1.1

La ruta local `/demo/real-estate/` usa un proveedor sintético determinista separado que no importa modelos ni utilidades de base de datos. Solo está habilitada en los settings locales de desarrollo/prueba y para solicitudes loopback. Tiene 250 espacios ficticios, doce pisos, acentos, estados individuales diversos y activos bajo un piso 10 inactivo. N908/Thanos se identifica como ejemplo ficticio. No hay médicos, pacientes, credenciales, CRUD ni consultas al catálogo operativo.

La página presenta jerarquía de ejemplo, resumen, búsqueda por identificador/descripción, filtros de piso y disponibilidad, estados expresados con texto y resultados vacíos. Los colores son tokens CSS locales configurables; no se inventó un logotipo de CMC. El portal Astro público conserva su independencia y no enlaza a esta vista interna.

Pruebas automatizadas: HTML semántico es-MX, encabezados, etiquetas, salto al contenido, foco visible y secuencia de teclado; reflujo móvil/tableta/escritorio y texto 200%; movimiento reducido; axe-core WCAG 2.2 AA; demo y API denegada con PostgreSQL detenido. Las capturas están en `reports/F1.1/screenshots/` y las ejecuciones en `accessibility/`.

El checklist humano específico se conserva en `reports/F1.1/manual-accessibility-checklist.md`. No se atribuye una revisión con NVDA, dispositivo táctil, navegador o fecha a una persona sin evidencia. Las seis comprobaciones humanas F0.2 se registran como PASS reportado por el propietario en un complemento separado; no se reutilizan como validación de esta interfaz nueva. Axe y Playwright no demuestran conformidad total ni sustituyen las pruebas humanas pendientes.

Para iniciar sin PostgreSQL use `uv run python backend/manage.py run_catalog_demo`. El adaptador WSGI local escucha solo loopback y evita el preflight de migraciones de runserver; conserva URLs, settings de base, readiness y DenyAll. Los checks y migraciones del backend operativo siguen siendo obligatorios por separado. No es un servidor productivo.
