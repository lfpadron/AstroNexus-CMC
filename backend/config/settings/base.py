"""Shared settings. No secrets or database fallbacks."""

import os
from pathlib import Path

from dotenv import load_dotenv

from config.environment import hosts, required, secret_key

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR.parent / ".env", override=False)
SECRET_KEY = secret_key()
DEBUG = False
ALLOWED_HOSTS = hosts()
INSTALLED_APPS = [
    "apps.file_security",
    "apps.documents",
    "apps.tickets",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "rest_framework",
    "apps.core",
    "apps.audit",
    "apps.real_estate",
    "apps.identity",
    "apps.real_estate_relationships",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.CorrelationMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.identity.middleware.PortalMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "apps.core.context.institution",
            ]
        },
    }
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": required("DATABASE_NAME"),
        "USER": required("DATABASE_USER"),
        "PASSWORD": required("DATABASE_PASSWORD"),
        "HOST": required("DATABASE_HOST"),
        "PORT": os.environ.get("DATABASE_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "OPTIONS": {"connect_timeout": 3},
    }
}
AUTH_USER_MODEL = "core.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "apps.identity.passwords.InstitutionPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]
IDENTITY_PRIVATE_ROOT = Path(
    os.environ.get("IDENTITY_PRIVATE_ROOT", BASE_DIR.parent / ".cache" / "identity-private")
)
IDENTITY_KEY_FILE = Path(
    os.environ.get(
        "IDENTITY_KEY_FILE", BASE_DIR.parent / ".cache" / "identity-keys" / "primary.key"
    )
)
IDENTITY_ENCRYPTION_KEYS = os.environ.get("IDENTITY_ENCRYPTION_KEYS", "")
IDENTITY_LOCAL_MAIL = False
PORTAL_PUBLIC_URL = os.environ.get("PORTAL_PUBLIC_URL", "http://127.0.0.1:4321/")
PORTAL_ORIGIN = os.environ.get("PORTAL_ORIGIN", "http://127.0.0.1:8000")
IDENTITY_PASSWORD_MIN = 12
IDENTITY_PASSWORD_MAX = 20
IDENTITY_REAUTH_SECONDS = 300
IDENTITY_TOTP_WINDOW = 1
IDENTITY_UPLOAD_TTL = 1800
TICKETS_SYNTHETIC_UPLOADS = os.environ.get("TICKETS_SYNTHETIC_UPLOADS", "") == "1"
FILE_SCAN_TRANSPORT = os.environ.get("FILE_SCAN_TRANSPORT", "disabled")
FILE_SCAN_ENGINE = os.environ.get("FILE_SCAN_ENGINE", "podman")
FILE_SCAN_CONTAINER = os.environ.get("FILE_SCAN_CONTAINER", "astronexus-cmc_antimalware_1")
FILE_SCAN_HOST = os.environ.get("FILE_SCAN_HOST", "antimalware")
FILE_SCAN_PORT = int(os.environ.get("FILE_SCAN_PORT", "3310"))
FILE_SCAN_TIMEOUT_SECONDS = int(os.environ.get("FILE_SCAN_TIMEOUT_SECONDS", "20"))
FILE_SCAN_MAX_SIGNATURE_HOURS = int(os.environ.get("FILE_SCAN_MAX_SIGNATURE_HOURS", "48"))
DOCUMENTS_SYNTHETIC_FILES = os.environ.get("DOCUMENTS_SYNTHETIC_FILES", "") == "1"
DOCUMENTS_SYNTHETIC_HASHES = tuple(
    value for value in os.environ.get("DOCUMENTS_SYNTHETIC_HASHES", "").split(",") if value
)
TICKETS_SYNTHETIC_HASHES = tuple(
    value for value in os.environ.get("TICKETS_SYNTHETIC_HASHES", "").split(",") if value
)
IDENTITY_RATE_LIMITS = {
    "login": (5, 900),
    "mfa": (5, 300),
    "recovery": (3, 900),
    "resend": (5, 3600),
    "activation": (5, 900),
}
LANGUAGE_CODE = "es-mx"
LANGUAGES = [("es-mx", "Español (México)")]
TIME_ZONE = "America/Mexico_City"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["apps.core.permissions.DenyAll"],
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.NamespaceVersioning",
    "DEFAULT_VERSION": "v1",
    "ALLOWED_VERSIONS": ["v1"],
}
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
FILE_UPLOAD_HANDLERS = ["apps.identity.uploads.BoundedMemoryUploadHandler"]
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "apps.core.logging.SafeJSONFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.server": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}
