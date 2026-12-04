"""Explicit privileged migration connection; never run the web server with this."""

from config.environment import required

from .base import *  # noqa: F403
from .base import DATABASES

DATABASES["default"]["USER"] = required("DATABASE_MIGRATION_USER")
DATABASES["default"]["PASSWORD"] = required("DATABASE_MIGRATION_PASSWORD")
