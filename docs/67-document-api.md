# API interna documental

Base: `/api/v1/documents/`. Autenticación por sesión y CSRF para mutaciones, sin registro público. Cuenta, institución, actor, scan y decisiones de autorización no se aceptan desde valores arbitrarios del cliente. Se validan claves cerradas, UUID, tipos y contador de revisión. Las respuestas privadas usan no-store. La API solo se considera habilitada según la matriz de permisos ejecutada.

| Ruta relativa | Método y propósito |
|---|---|
| `/`, `pending/` | GET de lista/búsqueda o pendientes, con paginación autorizada. |
| `categories/` | GET autorizado; POST de categoría y política con facultad de custodia. |
| `drafts/`, `drafts/<uuid>/` | Preparación, consulta y edición autorizadas; revisión esperada en cambios. |
| `drafts/<uuid>/files/` | POST de archivo, validación y conservación privada. |
| `drafts/<uuid>/files/<file>/rescan/` | POST confirmado: agrega observación de seguridad. |
| `drafts/<uuid>/files/<file>/preview/` | POST de consulta para revisión; no es lectura publicada. |
| `drafts/<uuid>/audience/` | GET de conteos de audiencia de la revisión guardada. |
| `drafts/<uuid>/actions/<action>/` | POST de transición cerrada y autorizada. |
| `<version>/` | GET de metadatos autorizados; historial expresamente solicitado. |
| `<version>/files/<file>/` | POST de consulta o descarga de bytes exactos. |
| `<version>/acknowledge/` | POST con confirmación booleana expresa y acceso previo propio. |
| `<version>/measures/<action>/` | POST de revocación o restricción con motivo. |
| `<version>/metrics/` | GET de indicadores autorizados. |
| `export/` | POST de Excel con filtros y modalidad nominal/agregada autorizada. |

La referencia de versión es el UUID de DocumentVersion, no el UUID permanente de Document. Las revisiones no son números de versión publicada. Los formularios usan las mismas reglas de servidor. Un error no revela metadatos de una entidad que el actor no puede consultar.

El contrato futuro de F4 deberá conservar versión exacta, hash, audiencia equivalente y comprobación actual antes de entregar un derivado. Los endpoints actuales no habilitan resúmenes automáticos, calendario, notificaciones externas ni acceso general a texto privado.
