# Accesibilidad humana F1.2

Estado: NOT RUN. Ninguna fila fue ejecutada por una persona durante esta entrega. Axe, teclado automatizado, emulación móvil y tamaño de texto CSS se reportan por separado; no equivalen a lector, zoom real ni dispositivo físico.

Persona: pendiente. Fecha: pendiente. Navegador/versión: pendiente. Sistema: pendiente. Lector/versión: pendiente. Dispositivo: pendiente. Mediciones y observaciones: pendientes.

Usar exclusivamente la demostración sintética descrita en [operación local](../../docs/37-local-identity-operations.md). No adjuntar contraseñas, enlaces, QR, códigos ni datos personales.

| ID | Comprobación | Pasos | Resultado esperado | Estado |
|---|---|---|---|---|
| F12-MAN-A11Y-001 | Teclado | Recorrer acceso, perfil, invitaciones, calendario y Excel con Tab, Shift+Tab, Enter y Escape. | Salto usable, orden lógico, foco visible y ninguna trampa. | NOT RUN |
| F12-MAN-A11Y-002 | Lector de pantalla | Con NVDA o equivalente recorrer títulos, regiones, formularios, errores, tabla de diferencias y estados. | Nombres, roles, instrucciones y errores comprensibles sin depender de lo visual. | NOT RUN |
| F12-MAN-A11Y-003 | Zoom | Ampliar el navegador realmente a 200% y 400%; completar un formulario y leer resultados. | Sin pérdida de información, acciones ni superposición. | NOT RUN |
| F12-MAN-A11Y-004 | Reflujo | Reducir a 320 CSS px y girar el dispositivo en acceso, perfil, calendario y diferencias. | Sin desplazamiento horizontal general; tablas conservan contexto accesible. | NOT RUN |
| F12-MAN-A11Y-005 | Contraste | Medir texto, controles, foco y estados; revisar alto contraste. | WCAG 2.2 AA: texto normal 4.5:1, grande 3:1, controles/foco 3:1 donde corresponda. | NOT RUN |
| F12-MAN-A11Y-006 | Dispositivo táctil | Usar un teléfono físico, teclado en pantalla y orientaciones. | Objetivos alcanzables, etiquetas persistentes y ninguna acción solo por hover. | NOT RUN |
| F12-MAN-A11Y-007 | Activación | Crear una invitación sintética y abrirla; enviar perfil incompleto, corregirlo y activar. | Instrucciones claras, errores asociados; GET no activa; doble envío no duplica. | NOT RUN |
| F12-MAN-A11Y-008 | Contraseña | Probar longitud 11/12/20/21, secuencias y 0/2/3 signos; pegar y mostrar/ocultar. | Reglas DEC-017 entendibles; pegar permitido; estado del botón anunciado. | NOT RUN |
| F12-MAN-A11Y-009 | MFA | Configurar TOTP con autenticador propio de prueba y alternativa textual privada. | Instrucciones accesibles, error útil, confirmación antes de habilitar; no registrar QR ni secretos. | NOT RUN |
| F12-MAN-A11Y-010 | Recuperación | Usar un código sintético de recuperación y configurar factor nuevo; repetir el código. | Se entiende la restricción temporal, el uso único y la recuperación del acceso. | NOT RUN |
| F12-MAN-A11Y-011 | Comprensión de errores | Provocar credenciales inválidas, acceso denegado, conflicto y fallo de red. | Mensajes accionables sin revelar existencia de cuentas ni detalles internos. | NOT RUN |
| F12-MAN-A11Y-012 | Suplencias | Con datos sintéticos programar ausencia, reemplazo, conflicto y retorno. | Fechas y zona horaria claras; nombrado/habilitado distinguibles; límite y cobertura comprensibles. | NOT RUN |
| F12-MAN-A11Y-013 | Excel | Cargar un XLSX sintético con errores; corregir, revisar diferencias y aplicar. | Errores fila/columna claros; revisión completa y confirmación distinguible; resultado anunciado. | NOT RUN |
| F12-MAN-A11Y-014 | Expiración de sesión | Mantener una sesión de prueba inactiva hasta aviso y expiración; probar reautenticación. | Aviso comprensible, regreso al acceso sin exponer datos y duración no prolongada por polling. | NOT RUN |

Registrar resultados y evidencia en una ejecución nueva. No modificar esta lista para simular una validación ni transferir los PASS reportados de F1.1.
