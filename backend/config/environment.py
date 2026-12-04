"""Fail-closed parsing of environment configuration."""

import os

from django.core.exceptions import ImproperlyConfigured


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing required setting: {name}")
    return value


def hosts() -> list[str]:
    values = [value.strip() for value in required("DJANGO_ALLOWED_HOSTS").split(",")]
    if any(not value or value == "*" for value in values):
        raise ImproperlyConfigured("Explicit DJANGO_ALLOWED_HOSTS are required")
    return values


def secret_key() -> str:
    value = required("DJANGO_SECRET_KEY")
    if len(value) < 50 or value.startswith("django-insecure-") or len(set(value)) < 5:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a generated strong secret")
    return value
