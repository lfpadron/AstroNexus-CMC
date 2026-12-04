# ADR-001 — Monolito modular y superficies separadas

Estado: adoptado para F0.0/F0.1. Contexto: entrega acelerada, historia institucional y una institución inicial. Decisión: Django modular/REST versionada, PostgreSQL y Templates; Astro estático independiente. No microservicios ni módulos vacíos. HTMX se incorpora cuando exista interacción privada necesaria.

Consecuencias: transacciones y pruebas simples; una unidad de despliegue backend; acoplamientos se controlan mediante servicios de dominio. Público funciona sin backend. SaaS/múltiples instituciones requieren controles adicionales explícitos; no se prometen hoy.
