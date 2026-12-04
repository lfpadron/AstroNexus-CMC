import json
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from apps.audit.models import AuditEvent, validate_metadata
from apps.audit.service import record_event
from apps.core import views
from apps.core.logging import SafeJSONFormatter
from apps.core.middleware import CorrelationMiddleware, correlation_id
from apps.core.models import User
from apps.core.permissions import DenyAll
from config.environment import hosts, required, secret_key
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.http import HttpRequest, HttpResponse
from django.test import Client, RequestFactory
from rest_framework.request import Request
from rest_framework.views import APIView

from scripts.init_env import initialize


def test_ENV_001_env_generation_preserves_existing(tmp_path: Path) -> None:
    (tmp_path / ".env.example").write_text(
        "DJANGO_SECRET_KEY=\nDATABASE_PASSWORD=\nDATABASE_MIGRATION_PASSWORD=\nPOSTGRES_PASSWORD=\n",
        encoding="utf-8",
    )
    assert initialize(tmp_path)
    first = (tmp_path / ".env").read_text(encoding="utf-8")
    assert all(len(line.split("=", 1)[1]) >= 50 for line in first.splitlines())
    assert not initialize(tmp_path)
    assert (tmp_path / ".env").read_text(encoding="utf-8") == first


def test_SEC_003_missing_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ABSENT_REQUIRED_SETTING", raising=False)
    with pytest.raises(ImproperlyConfigured):
        required("ABSENT_REQUIRED_SETTING")
    monkeypatch.setenv("ABSENT_REQUIRED_SETTING", " value ")
    assert required("ABSENT_REQUIRED_SETTING") == "value"


@pytest.mark.parametrize("value", ["*", "localhost,", ",localhost"])
def test_SEC_003_reject_wildcard_hosts(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", value)
    with pytest.raises(ImproperlyConfigured):
        hosts()


@pytest.mark.parametrize("value", ["short", "x" * 64, "django-insecure-" + "abc123" * 12])
def test_SEC_003_reject_weak_secrets(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_SECRET_KEY", value)
    with pytest.raises(ImproperlyConfigured):
        secret_key()


def test_SEC_003_valid_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "localhost, 127.0.0.1")
    monkeypatch.setenv(
        "DJANGO_SECRET_KEY", "synthetic-only-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ-abcd"
    )
    assert hosts() == ["localhost", "127.0.0.1"]
    assert len(secret_key()) > 50


def test_SEC_004_liveness_no_database(client: Client) -> None:
    response = client.get("/api/v1/health/live/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "no-store" in response["Cache-Control"]
    assert uuid.UUID(response["X-Correlation-ID"])
    assert client.post("/api/v1/health/live/").status_code == 405


@pytest.mark.django_db
def test_DB_001_readiness_real_postgresql(client: Client) -> None:
    assert connection.vendor == "postgresql"
    assert client.get("/api/v1/health/ready/").json() == {"status": "ok"}
    assert connection.settings_dict["NAME"].startswith("test_")


@pytest.mark.django_db
def test_SEC_004_readiness_database_failure(client: Client) -> None:
    # Real PostgreSQL permission/schema failure, not a mocked dependency.
    with connection.cursor() as cursor:
        cursor.execute("SET search_path TO pg_catalog")
    try:
        with transaction.atomic():
            response = client.get("/api/v1/health/ready/")
            assert response.status_code == 503
            assert response.json() == {"status": "unavailable"}
            transaction.set_rollback(True)
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SET search_path TO public")


def test_SEC_005_no_registration_or_admin(client: Client) -> None:
    for url in ("/register/", "/admin/", "/api/v1/users/"):
        assert client.get(url).status_code == 404


def test_SEC_008_default_deny() -> None:
    assert not DenyAll().has_permission(Request(HttpRequest()), APIView())


@pytest.mark.django_db
def test_SEC_006_007_identity_is_permanent() -> None:
    user = User.objects.create_user("Synthetic@EXAMPLE.INVALID", "test-password-only")
    original = user.pk
    assert isinstance(original, uuid.UUID)
    assert user.email == "synthetic@example.invalid"
    assert user.check_password("test-password-only")
    assert user.password != "test-password-only"
    user.email = "changed@example.invalid"
    user.save()
    user.refresh_from_db()
    assert user.pk == original
    assert str(user) == str(original)
    assert user.created_at.utcoffset().total_seconds() == 0  # type: ignore[union-attr]


@pytest.mark.django_db
def test_SEC_006_email_unique_case_insensitive() -> None:
    User.objects.create_user("synthetic@example.invalid")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create(email="SYNTHETIC@EXAMPLE.INVALID")


def test_SEC_006_invalid_user_and_superuser() -> None:
    with pytest.raises(ValueError):
        User.objects.create_user("")
    with pytest.raises(ValidationError):
        User.objects.create_user("invalid")
    with pytest.raises(ValidationError):
        User.objects.create_superuser("synthetic@example.invalid")


@pytest.mark.django_db
def test_AUD_001_005_create_event_utc_correlation() -> None:
    identifier = uuid.uuid4()
    token = correlation_id.set(str(identifier))
    try:
        event = record_event(
            "foundation.checked", metadata={"outcome": "success", "reason_code": "baseline"}
        )
    finally:
        correlation_id.reset(token)
    event.refresh_from_db()
    assert event.correlation_id == identifier
    assert event.timestamp.utcoffset().total_seconds() == 0  # type: ignore[union-attr]
    assert abs((datetime.now(UTC) - event.timestamp).total_seconds()) < 10
    other = record_event("foundation.checked", correlation_id=uuid.uuid4())
    assert event.pk != other.pk
    assert other.metadata == {}
    assert record_event("foundation.checked").correlation_id


@pytest.mark.parametrize(
    "metadata",
    [
        [],
        "secret",
        {"token": "secret"},
        {"outcome": "password"},
        {"outcome": {"nested": "secret"}},
        {"outcome": "x" * 600},
    ],
)
def test_AUD_006_reject_unapproved_metadata(metadata: Any) -> None:
    with pytest.raises(ValidationError):
        validate_metadata(metadata)


@pytest.mark.django_db
def test_AUD_006_reject_unregistered_event() -> None:
    with pytest.raises(ValidationError):
        record_event("secret-material")


@pytest.mark.django_db
def test_AUD_007_model_changes_rejected() -> None:
    event = record_event("foundation.checked")
    with pytest.raises(ValidationError):
        event.save()
    with pytest.raises(ValidationError):
        event.delete()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_auditevent SET channel='web'",
        "DELETE FROM audit_auditevent",
        "TRUNCATE audit_auditevent",
    ],
)
def test_AUD_007_database_rejects_mutations(statement: str) -> None:
    record_event("foundation.checked")
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(statement)
    assert AuditEvent.objects.count() == 1


@pytest.mark.django_db
def test_AUD_006_bulk_insert_cannot_bypass_metadata_guard() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        AuditEvent.objects.bulk_create(
            [
                AuditEvent(
                    event_type="foundation.checked",
                    entity_type="system",
                    channel="system",
                    metadata={"token": "secret"},
                )
            ]
        )


def test_SEC_004_logging_never_serializes_secrets() -> None:
    record = logging.LogRecord("app", logging.ERROR, "ignored", 1, "token=secret", (), None)
    output = SafeJSONFormatter().format(record)
    assert "secret" not in output
    assert json.loads(output)["event"] == "technical_log"


def test_AUD_004_correlation_cleanup_on_failure() -> None:
    def failure(request: HttpRequest) -> HttpResponse:
        assert correlation_id.get()
        raise RuntimeError("synthetic")

    with pytest.raises(RuntimeError):
        CorrelationMiddleware(failure)(HttpRequest())
    assert correlation_id.get() == ""


def test_A11Y_backend_template(client: Client) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert b'lang="es-MX"' in response.content
    assert b'id="main"' in response.content


@pytest.mark.parametrize(
    "handler,status", [(views.bad_request, 400), (views.forbidden, 403), (views.not_found, 404)]
)
def test_SEC_004_error_handlers(handler: Any, status: int) -> None:
    response = handler(RequestFactory().get("/"), RuntimeError("secret"))
    assert response.status_code == status
    assert b"secret" not in response.content


def test_SEC_004_server_error() -> None:
    assert views.server_error(HttpRequest()).status_code == 500
