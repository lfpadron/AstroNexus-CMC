# Trazabilidad de consulta y lectura

GET de listado, metadatos, búsqueda, historial o pendientes no registra lectura. Consultar o descargar el archivo es un POST explícito con sesión y CSRF. Cuando la versión activa seguimiento, la entrega registra DOCUMENT_ACCESSED o DOCUMENT_DOWNLOADED. La previsualización del borrador se audita como revisión y no como lectura publicada.

Confirmar exige otro POST, casilla expresamente marcada, permiso actual, versión vigente que solicite confirmación y consulta o descarga previa de esa misma persona y versión. La clave única usuario+versión y la transacción hacen idempotente el doble envío. Una versión nueva empieza sin confirmaciones heredadas. Ningún evento acredita comprensión, firma jurídica, satisfacción ni aceptación contractual.

Cada evento conserva todas las asociaciones inmobiliarias activas aplicables, incluso las que no fueron necesarias para autorizarlo. Se guardan UUID de consultorio, relación, torre y piso, código histórico, tipo de relación, entidad representada y `provided_access`. No se obliga a elegir un consultorio para leer un documento institucional. Una relación terminada después no altera esa fotografía.

Los indicadores distinguen personas de eventos: destinatarios originales, actuales, incorporados después, personas sin cuenta, confirmantes actuales, pendientes actuales y confirmaciones históricas. Una persona con varios consultorios cuenta una vez en el total institucional. El denominador cero se presenta sin porcentaje, no como cumplimiento total.

Una persona sin cuenta aparece en la población institucional que corresponda, pero no puede tener una lectura ficticia. Un nuevo integrante obtiene los pendientes vigentes de su audiencia. El representante confirma a su nombre; el representado no recibe automáticamente confirmación. La conservación de confirmaciones antiguas no concede acceso actual.

Para los reportes, el corte define audiencia y pendientes actuales; los filtros de fecha seleccionan eventos. Consultar [Excel](66-document-excel.md) para evitar confundir ambas poblaciones.
