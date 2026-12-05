"""Local HTTP only; production is configured separately."""

from .base import *  # noqa: F403

DEBUG = True
CATALOG_DEMO_ENABLED = True
IDENTITY_LOCAL_MAIL = True
