# ADR-022 — Selector inmobiliario reutilizable

Estado: adoptado, DEC-047.

La lista de cientos de casillas de representación dificulta búsqueda, navegación y conservación de selecciones.

Un widget Django reutilizable prepara opciones UUID autorizadas y un control HTML nativo. JavaScript sin dependencia adicional agrega búsqueda por identificador/descripción, filtros de torre/piso, páginas de 25 opciones y selección actual visible. Filtrar o cambiar página no modifica el conjunto seleccionado; quitar y limpiar son acciones explícitas. No existe selección masiva implícita.

Consecuencia: se comparte el componente entre representaciones y tickets. Sin JavaScript queda el control nativo; el servidor vuelve a comprobar UUID, ámbito y relaciones. La paginación es de presentación y el conjunto autorizado se entrega al cliente, por lo que un catálogo mucho mayor requeriría búsqueda paginada de servidor y nuevas pruebas. Axe y teclado automatizado no sustituyen la revisión humana del componente.
