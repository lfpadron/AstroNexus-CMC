# Notificaciones — especificación F5

Módulo central futuro consume eventos de negocio mediante outbox transaccional. Canales iniciales: interno y correo. Posteriores: Telegram, push y pantallas. Preferencias de contacto no conceden permiso al contenido.

Antes de enviar: reevaluar audiencia vigente y consentimiento/preferencia aplicable, validar destinatario, plantilla traducible, idempotencia por evento/destinatario/canal, reintentos acotados y registro del resultado. Desduplicar correos/contactos y evitar envíos a contactos meramente informativos.

Externos solo mensaje mínimo y enlace que exige autorización actual; no incluir archivos, detalles financieros o contenido clínico. Revocar cachés/enlaces al cambiar permisos. Mensajes en pantalla requieren clasificación apta para público. Reportes de entrega no equivalen a lectura.

F0.1 usa backend de correo `dummy`: no se envían mensajes reales. Redis/Celery, colas y proveedores no instalados. Pendientes: política de retención, horarios, opt-out por categoría, rebotes y escalamiento de fallos.
