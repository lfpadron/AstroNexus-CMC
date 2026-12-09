# ADR-028 — Entrada local única e instancia persistente Preview

Estado: implementada para revisión F3.1. Interpretación técnica de DEC-063–072; no añade decisiones institucionales.

Nginx sirve el Astro compilado y remite `/portal/` y `/api/v1/` a Django, en una red interna del proyecto. Solo el proxy publica `127.0.0.1:8080`; PostgreSQL conserva su puerto loopback histórico y Django Preview no publica ninguno. El backend de desarrollo anterior queda separado. El portal público no necesita consultar PostgreSQL ni Django; una indisponibilidad privada devuelve 503 con una página estática comprensible, sin sesión ni metadatos privados.

La configuración Preview exige una base `f3_demo_preview_<uuid>`, origen HTTP loopback específico y DEBUG falso. No altera producción ni confía en encabezados reenviados por clientes. Nginx fija Host, retira Forwarded/X-Forwarded y URLs alternativas, limita tamaño y tiempos, no almacena respuestas privadas ni registra URLs. Las rutas privadas y los archivos documentales conservan autorización Django. El servicio se ejecuta sin privilegios, con sistema de archivos de solo lectura, `/tmp` temporal y capacidades retiradas.

Imagen base: `docker.io/nginxinc/nginx-unprivileged@sha256:e2a8fca8aa356d66159aaf8a877a9c126773635adf210503eefaaeaffeed6ad7`, identificada localmente como 1.30.6-alpine, UID 101, revisión upstream `bb7393196554e11f7ba95452856d8b5faff217bf`. El digest procede de la imagen inspeccionada; cambiarlo requiere una revisión nueva. Referencias de implementación: [proxy HTTP de Nginx](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) e [imagen Nginx sin privilegios](https://github.com/nginx/docker-nginx-unprivileged).

La prueba real de caída detectó una dirección de backend retenida por Nginx después de reiniciar el contenedor. Se usa ahora un upstream en zona compartida con `resolve`, DNS de la red interna obtenido de `/etc/resolv.conf` y vigencia de cinco segundos. La configuración se materializa en `/tmp` sin escribir la imagen ni el bind de configuración. No se consulta un DNS externo para resolver el servicio interno. Esto permite recuperación sin reiniciar el portal público. Referencia: [resolución dinámica upstream de Nginx](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#resolve).

La preparación copia una demo F3 compatible a base y carpeta nuevas, comprueba hashes, prepara escenarios solo en esa copia y activa la referencia al final. El arranque reutiliza la referencia; no ejecuta fixtures, migraciones sobre orígenes, cambios de contraseña ni reactivaciones. Un bloqueo de archivo del sistema operativo serializa las operaciones incompatibles; el cierre del proceso libera el bloqueo, sin borrados basados en antigüedad.

Respaldo y reset requieren detener el portal. Los respaldos separan dump/archivos y custodia local de clave; no prueban custodia independiente. La restauración crea otro UUID/base, compara datos y esquema y conserva la referencia activa. El reset conserva la instancia anterior y cambia la referencia atómicamente solo al terminar. No se instala scheduler ni servicio de Windows.

LAN permanece bloqueada hasta contar con certificado confiable para los dispositivos y restricción de red verificable. El comando de habilitación informa BLOCKED, sin modificar firewall, certificados o configuración global. No se ofrece HTTP abierto a LAN como alternativa.

## Almacenamiento privado en Windows y Podman

La prueba real de invitación detectó que el bind de Windows se presenta como UID 0/modo 0777 y no permite al usuario 10001 aplicar chmod. Una captura local quedó FAILED; se conserva ese intento y no se retiró el control de privacidad.

Cada instancia utiliza ahora un volumen Linux nombrado con su UUID, etiqueta de pertenencia y marcador de preparación completa. Un contenedor efímero sin red prepara la copia verificada, con las capacidades mínimas de propietario necesarias; el backend sigue como UID 10001, raíz de solo lectura y sin capacidades. No se eliminan volúmenes. Los arranques siguientes verifican y reutilizan ese volumen; no vuelven a sembrarlo.

Al detener o respaldar, se conserva un snapshot cifrado/privado de los archivos actuales y de la copia local anterior, se verifican hashes y se actualiza la copia Windows protegida por ACL. La clave permanece fuera del volumen y del bundle ordinario. La copia Windows puede quedar rezagada mientras el backend está activo; el volumen es la fuente operativa. Los archivos de documentos y evidencias son exclusivamente sintéticos.

Referencia técnica: [permisos de archivos WSL](https://learn.microsoft.com/en-us/windows/wsl/file-permissions) y [volúmenes Podman](https://docs.podman.io/en/latest/markdown/podman-run.1.html). No se cambió la configuración global de WSL ni se habilitó metadata.
