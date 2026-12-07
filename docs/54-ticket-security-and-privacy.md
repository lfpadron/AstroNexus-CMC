# Seguridad y privacidad F2

El sistema gestiona incidencias y servicios institucionales; no es un expediente clínico. Los formularios indican que no se incluyan datos clínicos ni credenciales. No se incorporan usuarios reales ni publicación externa en esta fase.

La sesión autentica al actor; el servidor determina institución, ámbito, representación y vigencia. Formularios con CSRF, confirmación y versión evitan mutaciones por GET y actualizaciones silenciosas. La API ofrece comandos explícitos, contratos cerrados y paginación, sin CRUD genérico de estado ni confianza en IDs del cliente. Los resultados ajenos y enlaces relacionados se filtran antes de exponerlos.

Las notas internas tienen permiso separado y nunca aparecen en respuestas ordinarias, notificaciones mínimas ni exportaciones comunes. Una nota o evidencia interna no se vuelve pública al transferir un ticket. Cada descarga reevalúa el acceso. No se registran cuerpos de documentos, texto libre, contraseñas, secretos, cookies ni tokens en logs técnicos.

El rol ordinario de PostgreSQL conserva SELECT/INSERT sobre bitácora, transiciones, relaciones, notificaciones y AstroTrace; no recibe UPDATE/DELETE/TRUNCATE sobre esos historiales. Los demás registros de tickets permiten actualizaciones controladas por triggers y no borrado. El rol de migraciones es distinto. No se afirma resistencia frente a operadores con privilegios para modificar funciones, tablas o claves.

La auditoría usa metadatos cerrados y acotados. Las ampliaciones tienen migraciones y pruebas directas PostgreSQL; no se retiran controles históricos. El identificador UUID evita enumeración trivial, pero la seguridad depende del permiso por recurso.

Los archivos originales y saneados permanecen cifrados en almacenamiento privado. Falta scanner antimalware efectivo, por lo que los archivos reales están bloqueados. También permanecen pendientes HTTPS y endurecimiento productivo, scanner OCI efectivo, prueba independiente Docker/Ubuntu, política de retención y custodia fuera del equipo. La revisión humana de accesibilidad sigue siendo una actividad separada.

El tablero muestra avisos de emergencia: no sustituye los protocolos ni canales de emergencia del CMC. La prioridad Crítica no crea SLA, automatizaciones externas ni alerta de emergencia garantizada.
