"""Isolated synthetic Preview with an explicit optional LAN HTTP test address."""

import ipaddress
import os
from copy import deepcopy
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import DATABASES as BASE_DATABASES
from .base import PORTAL_ORIGIN

DATABASES = deepcopy(BASE_DATABASES)
DATABASES["default"]["CONN_MAX_AGE"] = 0
if not str(DATABASES["default"]["NAME"]).startswith("f3_demo_preview_"):
    raise ImproperlyConfigured("Preview requires its isolated synthetic database")
origin = urlsplit(PORTAL_ORIGIN)
if origin.scheme != "http" or origin.hostname != "127.0.0.1" or not origin.port:
    raise ImproperlyConfigured("Preview currently supports explicit loopback origins only")
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1"]
lan_address = os.environ.get("PREVIEW_LAN_HTTP_ADDRESS", "")
if lan_address:
    try:
        lan_ip = ipaddress.IPv4Address(lan_address)
        if not any(
            lan_ip in ipaddress.IPv4Network(network)
            for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        ):
            raise ValueError("Private LAN required")
    except ValueError as exc:
        raise ImproperlyConfigured("Preview LAN requires one explicit private IPv4") from exc
    ALLOWED_HOSTS.append(str(lan_ip))
CSRF_TRUSTED_ORIGINS: list[str] = []
USE_X_FORWARDED_HOST = False
SECURE_PROXY_SSL_HEADER = None
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False
IDENTITY_LOCAL_MAIL = True
CATALOG_DEMO_ENABLED = False
PREVIEW_VERSION = "Preview 0.1"
PORTAL_PUBLIC_URL = "/"
