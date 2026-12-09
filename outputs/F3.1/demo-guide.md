# Preview 0.1 — recorrido sintético para el comité

Duración aproximada: 20–25 minutos, sin instalación inicial. Dos personas pueden usar dos navegadores independientes en esta laptop. Persona A opera médico/propietario; persona B alterna mantenimiento, responsable, supervisión, comité y administración técnica. Cada cambio de perfil requiere cerrar sesión. Los dispositivos físicos por LAN quedan pendientes de HTTPS confiable; no ignorar advertencias del navegador.

Abrir `start-astronexus.bat`. Consultar el CSV privado con `show-demo-users.bat`; contiene las contraseñas **iniciales**, escenarios, vigencias y la nota de MFA. No copiar credenciales a este documento. Los administradores requieren el segundo factor de la demo y habilitación vigente; el rol técnico no concede acceso a tickets o documentos. La cuenta `activation` está pendiente de activación y `suspended` representa una denegación esperada.

| Paso / tiempo | Perfil | Pantalla | Acción | Resultado esperado | Resultado que indicaría desviación |
|---|---|---|---|---|---|
| 1 · 1 min | Público | Inicio `http://127.0.0.1:8080/` | Revisar distintivo DEMO y ambos accesos | Ambos conducen al mismo formulario privado | Registro público, doble autenticación o exposición de credenciales |
| 2 · 1 min | Médico (`doctor`) | Inicio privado | Entrar, revisar funciones, pendientes y consultorios | Solo funciones autorizadas y contadores de su ámbito | Permisos administrativos por el nombre del acceso elegido |
| 3 · 2 min | Médico | Tickets → Crear | Crear incidencia sintética para mantenimiento, conservar folio; adjuntar solo fixture autorizado | UUID/folio permanente, descripción original y R0 | Archivo real aceptado o pérdida de descripción |
| 4 · 2 min | Mantenimiento (`staff`) | Tickets del área | Tomar ticket, registrar avance y nota interna | Trabajo acotado al área; nota restringida | Acceso a otra área o nota interna visible al solicitante |
| 5 · 2 min | Responsable (`manager`) / médico | Detalle de ticket | Proponer solución; médico rebota; repetir para R2 y aceptar solución final | Historial R0/R1/R2 conservado y cierre explícito | Folio cambiado, historia sustituida o rebote limitado artificialmente |
| 6 · 1 min | Supervisión (`supervisor`) | Supervisión y exportación | Revisar prioridades y descargar Excel con filtros | Crítica, Alta, Normal, Baja; exportación del ámbito autorizado | Orden alfabético o filas fuera del permiso |
| 7 · 3 min | Preparador (`manager`), aprobador (`supervisor`), publicador (`publisher`) | Gestión documental | Crear borrador, adjuntar fixture PDF exacto, seleccionar archivo, enviar, aprobar y publicar | Roles separados; versión publicada inmutable | Publicación sin revisión o sustitución de versión publicada |
| 8 · 2 min | Propietario (`owner`) | Lecturas pendientes → documento | Consultar/descargar y después confirmar expresamente | Descarga por sí sola no confirma lectura; POST explícito registra usuario/versión | Confirmación automática o atribuida a otra persona |
| 9 · 1 min | Supervisión / comité | Reportes documentales | Filtrar y exportar dos veces | Procesando, luego “Reporte Excel generado correctamente.”; el mensaje anterior desaparece al repetir | Éxito antes de recibir/verificar XLSX, doble envío o filtros perdidos |
| 10 · 1 min | Comité (`committee`) | Documentos y métricas | Revisar información permitida | Permisos agregados delimitados; sin nominal por simple pertenencia | Acceso nominal no autorizado |
| 11 · 1 min | Múltiples roles (`multiple`) | Inicio y menú | Revisar unión de funciones y consultorios | Accesos sin duplicados; ninguna lectura heredada de representados | Lectura atribuida a otra persona o funciones duplicadas |
| 12 · 2 min | Administración (`admin2`) | Personas e invitación | Mostrar persona sin cuenta, relación institucional y enlace de invitación capturado localmente | UUID/persona/relación separados de correo; no se envía correo real | Nueva persona duplicada o lectura heredada al activar cuenta |
| 13 · 1 min | Administración técnica (`admin`) | Inicio; rutas de negocio | Verificar MFA y denegación de documentos/tickets | Puede administrar cuentas solo con habilitación, sin negocio por ese rol | Acceso a negocio por ser administrador |
| 14 · 2 min | Ambas personas | Lanzadores y folio/documento guardados | Cerrar sesión, `stop-astronexus.bat`, `start-astronexus.bat`; volver al ticket y lectura | Persisten folio, ciclos, archivos y confirmación | Demo regenerada, contraseña restaurada o registros desaparecidos |

Para el paso documental usar exclusivamente los archivos indicados por el escenario privado preparado. No cargar archivos de trabajo institucional ni generar otros bytes pensando que el nombre basta para autorizar el archivo. La lista sintética se basa en SHA-256 exacto.

La prueba automatizada ejecutó además una invitación completa desde la UI, activación con correo cifrado capturado localmente y acceso de la persona vinculada, sin heredar confirmaciones. Para repetir manualmente la activación, el operador autorizado debe consultar la captura local siguiendo la [guía de identidad](../../docs/37-local-identity-operations.md); no publicar el token ni introducirlo en este guion. Si no se dispone de ese acceso privado, registrar ese paso como NOT RUN.

Al terminar, ejecutar `stop-astronexus.bat`. Para respaldo, con la demo detenida, ejecutar `backup-astronexus.bat`; conservar el paquete y su clave local separada. `reset-demo.bat` requiere escribir `REINICIAR`, crea otra instancia y conserva la anterior. No se necesita reset para repetir el uso cotidiano. La [guía operativa](../../docs/71-preview-local-operations.md) explica recuperación, cambio de instancia, tareas manuales y reservas.

Registrar resultados humanos en el [checklist F3.1](../../reports/F3.1/manual-accessibility-checklist.md). Las capturas y axe no sustituyen esta revisión.
