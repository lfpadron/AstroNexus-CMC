# Verified 2026-12-09: nginx 1.30.6-alpine; upstream unprivileged image, UID 101.
FROM docker.io/nginxinc/nginx-unprivileged@sha256:e2a8fca8aa356d66159aaf8a877a9c126773635adf210503eefaaeaffeed6ad7
COPY public/ /usr/share/nginx/html/
COPY static/ /usr/share/nginx/django-static/
COPY unavailable.html /usr/share/nginx/unavailable.html
USER 101:101
ENTRYPOINT []
CMD ["/bin/sh", "-ec", "resolver=$(awk '$1==\"nameserver\" && $2 ~ /^[0-9.]+$/ {print $2; exit}' /etc/resolv.conf); test -n \"$resolver\"; sed \"s/__RESOLVER__/$resolver/g\" /etc/nginx/nginx.conf > /tmp/preview-nginx.conf; exec nginx -c /tmp/preview-nginx.conf -g 'daemon off;'"]

