# ADR-024 — Audiencia histórica y resolución vigente

Estado: interpretación F3 de DEC-054, DEC-056 y DEC-062.

Se conserva la definición de audiencia de cada versión y se vuelve a resolver frente a cuentas, facultades y relaciones actuales en cada operación. Las dimensiones de un grupo se combinan con AND sobre el mismo consultorio; los grupos se combinan con OR. La relación de representación requiere DOCUMENT_VIEW, alcance y vigencia.

Los destinatarios originales se fotografían al publicar, incluso si la versión comienza a estar vigente después. La población actual se calcula al corte del reporte. Esta elección conserva quién estaba considerado al momento de la decisión de publicación y permite distinguir incorporaciones posteriores. No convierte una persona sin cuenta en destinatario confirmante.

Consecuencias: confirmar antes de perder una relación conserva historia y no acceso actual. Nuevos integrantes reciben pendientes vigentes sin editar la audiencia publicada. Búsqueda, conteos y fragmentos resuelven permisos antes de producir resultados. El costo de resolución se mide; no se introduce caché persistente de autorizaciones.
