"""Future deployment baseline; no deployment is authorized in F0.1."""

from copy import deepcopy

from django.core.exceptions import ImproperlyConfigured

from config.environment import required

from .base import *  # noqa: F403
from .base import DATABASES as BASE_DATABASES

DATABASES = deepcopy(BASE_DATABASES)

DEBUG = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
CSRF_TRUSTED_ORIGINS = required("DJANGO_CSRF_TRUSTED_ORIGINS").split(",")
if any(not origin.startswith("https://") or "*" in origin for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("Explicit HTTPS CSRF origins are required")
DATABASES["default"]["OPTIONS"] = {
    "connect_timeout": 3,
    "sslmode": "verify-full",
    "sslrootcert": required("DATABASE_SSL_ROOT_CERT"),
}
# No proxy header is trusted until the future reverse proxy is reviewed.
