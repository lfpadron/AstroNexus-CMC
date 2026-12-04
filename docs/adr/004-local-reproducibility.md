# ADR-004 — Dependencias y proveedor Compose local

Estado: adoptado. Contexto: Windows/Podman rootless con Docker Compose instalado; pipe de forwarding no disponible. Decisión: Python 3.14 sin degradación, Django 5.2 LTS, uv.lock, npm lockfile y podman-compose 1.6.0 como dependencia de desarrollo local. Wrapper selecciona proveedor/redacta salida sin cambios globales.

Consecuencias: documentar diferencias reales entre motores; ejecución Docker permanece pendiente mientras no exista motor. Cachés y dependencias excluidas de lint/typecheck. Construcción OCI y puertos loopback; no instalar globalmente. Los parches menores fijados en lockfiles se revisarán periódicamente.
