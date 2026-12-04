# ADR-002 — Identidad permanente mínima

Estado: adoptado. Contexto: correo puede cambiar, persona puede tener varios roles y relaciones. Decisión: modelo User personalizado desde migración 0001, UUID PK, correo único case-insensitive, contraseña Django; no superusuarios, panel ni flujos de alta operativos en F0.1.

Consecuencias: no migración tardía de AUTH_USER_MODEL; roles/membresías/perfiles futuros permanecen separados. Campos personales obligatorios se aplicarán al activar cuentas de F1.2; F0 solo crea datos sintéticos. DenyAll evita que autenticación por sí sola conceda permisos.
