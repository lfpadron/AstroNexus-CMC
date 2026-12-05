# Política autorizada e interpretaciones F1.2

DEC-017–024 constan en el registro de decisiones. Estas interpretaciones de implementación siguen las propuestas del mandato; no son decisiones institucionales adicionales.

Contraseñas: 12–20 caracteres ASCII imprimibles, excluidos espacios; al menos una letra A–Z, una a–z y un dígito 0–9. Se permiten cero, uno o dos signos de puntuación ASCII. Se rechazan segmentos de cuatro caracteres consecutivos (ascendentes/descendentes, sin distinguir caja) en alfabeto, dígitos y filas QWERTY. No se trata 7890 como secuencia circular. Se normalizan diacríticos únicamente para comparar identidad, nunca para autenticar o modificar la contraseña. Componentes de nombre, apellidos y parte local del correo de tres o más caracteres son significativos; se excluyen de, del, la, las, los, y. No se bloquea un dominio genérico aislado. Todas las entradas de establecimiento de contraseña usarán el mismo validador del servidor y el rechazo de comunes de Django.

La política del responsable es más restrictiva que la recomendación moderna: NIST SP 800-63B-4 recomienda admitir al menos 64 caracteres de máximo y no imponer reglas de composición. Se mantiene expresamente DEC-017; el límite 20 y las reglas pueden reducir opciones de frases y compatibilidad de contraseñas generadas. No se afirma alineación completa con NIST. Referencia: https://pages.nist.gov/800-63-4/sp800-63b.html .

Argon2id se usará mediante Django y argon2-cffi, conservando verificadores seguros de hashes anteriores. TOTP mediante PyOTP; cifrado autenticado mediante cryptography, con clave separada de los datos y respaldos. Sin criptografía propia. Las dependencias y parámetros se verificarán sobre Python 3.14; esta definición no sustituye mediciones.

Intervalos: timestamps UTC, presentación America/Mexico_City; [inicio, fin), término nulo representa intervalo abierto. La habilitación requiere simultáneamente cuenta, membresía, rol, nombramiento, periodo y MFA válidos. El conteo no utiliza sesiones. Se evaluarán límites en todos los puntos de cambio temporal, incluidos futuros, con serialización por institución y protección PostgreSQL.

La activación acredita control del correo invitado en ese instante; no verifica identidad civil, cédula profesional, propiedad ni representación. Company identifica empleador/prestador; LegalEntity para titularidad permanece en F1.3. TOTP no es resistente al phishing; passkeys quedan fuera de alcance actual.

Preparación local, operación real y publicación se evaluarán por separado. No habrá usuarios reales nuevos, correo real, cuentas compartidas ni credenciales predeterminadas.
