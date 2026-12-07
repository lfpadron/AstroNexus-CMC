"""Local HTTP only; production is configured separately."""

from .base import *  # noqa: F403
from .base import DATABASES

DEBUG = True
CATALOG_DEMO_ENABLED = True
IDENTITY_LOCAL_MAIL = True
# runserver uses short-lived request threads. Readiness polling must release
# each thread's PostgreSQL connection at request completion.
DATABASES["default"]["CONN_MAX_AGE"] = 0
