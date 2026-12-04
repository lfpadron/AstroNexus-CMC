import importlib
from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured
from dotenv import dotenv_values


def test_SEC_001_no_local_secrets_in_sources() -> None:
    root = Path(__file__).resolve().parents[1]
    values = dotenv_values(root / ".env")
    secrets = [
        value for key, value in values.items() if value and ("SECRET" in key or "PASSWORD" in key)
    ]
    sources = [
        *root.glob("*.toml"),
        *root.glob("*.yaml"),
        *root.glob("*.md"),
        *root.glob("*.json"),
        root / ".env.example",
    ]
    for directory in (
        "backend",
        "docs",
        "scripts",
        "tests",
        "infrastructure",
        "frontend/public-site/src",
    ):
        sources.extend(
            path
            for path in (root / directory).rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        )
    for path in sources:
        data = path.read_bytes()
        assert not any(secret.encode() in data for secret in secrets), (
            f"Local secret in {path.name}"
        )


def test_SEC_002_production_security_flags(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_CSRF_TRUSTED_ORIGINS", "https://synthetic.example.invalid")
    monkeypatch.setenv("DATABASE_SSL_ROOT_CERT", "synthetic-ca.pem")
    production = importlib.import_module("config.settings.production")
    assert production.DEBUG is False
    assert production.SECURE_SSL_REDIRECT
    assert production.SESSION_COOKIE_SECURE and production.CSRF_COOKIE_SECURE
    assert production.DATABASES["default"]["OPTIONS"]["sslmode"] == "verify-full"


def test_SEC_003_production_rejects_insecure_origins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_CSRF_TRUSTED_ORIGINS", "https://synthetic.example.invalid")
    monkeypatch.setenv("DATABASE_SSL_ROOT_CERT", "synthetic-ca.pem")
    production = importlib.import_module("config.settings.production")
    monkeypatch.setenv("DJANGO_CSRF_TRUSTED_ORIGINS", "http://synthetic.example.invalid")
    with pytest.raises(ImproperlyConfigured):
        importlib.reload(production)
