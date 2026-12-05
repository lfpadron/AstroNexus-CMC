"""Real PostgreSQL tests in a separate database."""

import os

from django.core.exceptions import ImproperlyConfigured

# Synthetic configuration, never usable for a production deployment.
os.environ.setdefault(
    "DJANGO_SECRET_KEY", "test-only-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ-abcdefghijk"
)
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")
os.environ.setdefault("DATABASE_NAME", "astronexus_cmc")
os.environ.setdefault("DATABASE_USER", "astronexus_app")
os.environ.setdefault("DATABASE_PASSWORD", "synthetic-tests-only")
os.environ.setdefault("DATABASE_HOST", "127.0.0.1")

from .base import *  # noqa: E402,F403
from .base import DATABASES

DEBUG = False
CATALOG_DEMO_ENABLED = True
DATABASES["default"]["USER"] = os.environ.get("DATABASE_MIGRATION_USER", "astronexus_owner")
DATABASES["default"]["PASSWORD"] = os.environ.get(
    "DATABASE_MIGRATION_PASSWORD", "synthetic-tests-only"
)
test_name = os.environ.get("TEST_DATABASE_NAME", "test_astronexus_cmc")
if not test_name.startswith("test_") or test_name == DATABASES["default"]["NAME"]:
    raise ImproperlyConfigured("Tests require a separate test_ database")
DATABASES["default"]["TEST"] = {"NAME": test_name}
# Real Argon2id parameters are retained in security and regression tests.
IDENTITY_LOCAL_MAIL = True
