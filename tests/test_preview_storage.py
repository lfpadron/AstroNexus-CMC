"""Fail-closed private storage and settings boundaries, without touching Podman."""

import importlib
import io
import sys
import tarfile
from pathlib import Path
from typing import Any

import pytest
from django.core.exceptions import ImproperlyConfigured

from scripts import preview_runtime, preview_state, preview_storage
from tests.test_preview_operations import preview_reference as preview_reference


@pytest.mark.parametrize(
    "database,origin,allowed",
    [
        ("astronexus_cmc", "http://127.0.0.1:8080", False),
        ("f3_demo_preview_unit", "https://127.0.0.1:8080", False),
        ("f3_demo_preview_unit", "http://external.example.test:8080", False),
        ("f3_demo_preview_unit", "http://127.0.0.1:8080", True),
    ],
)
def test_preview_settings_keep_production_and_database_isolation(
    monkeypatch: pytest.MonkeyPatch, database: str, origin: str, allowed: bool
) -> None:
    from config.settings import base

    monkeypatch.setattr(
        base, "DATABASES", {"default": {**base.DATABASES["default"], "NAME": database}}
    )
    monkeypatch.setattr(base, "PORTAL_ORIGIN", origin)
    sys.modules.pop("config.settings.preview", None)
    try:
        if allowed:
            settings = importlib.import_module("config.settings.preview")
            assert not settings.DEBUG and settings.ALLOWED_HOSTS == ["127.0.0.1"]
            assert not settings.USE_X_FORWARDED_HOST and settings.SECURE_PROXY_SSL_HEADER is None
            assert settings.CSRF_TRUSTED_ORIGINS == [] and settings.IDENTITY_LOCAL_MAIL
        else:
            with pytest.raises(ImproperlyConfigured):
                importlib.import_module("config.settings.preview")
    finally:
        sys.modules.pop("config.settings.preview", None)


@pytest.mark.parametrize("label,marker", [("foreign", "same"), ("same", "wrong")])
def test_private_volume_requires_instance_label_and_finished_initialization(
    preview_reference: dict[str, Any], monkeypatch: pytest.MonkeyPatch, label: str, marker: str
) -> None:
    monkeypatch.setattr(
        preview_runtime,
        "run",
        lambda *args, **kwargs: (
            preview_reference["instance_id"] if label == "same" else label
        ).encode(),
    )
    monkeypatch.setattr(preview_storage, "helper", lambda *args, **kwargs: marker.encode())
    with pytest.raises(preview_state.PreviewError):
        preview_storage.verify(preview_reference)


@pytest.mark.parametrize(
    "name,kind",
    [
        ("../outside", tarfile.REGTYPE),
        ("/absolute", tarfile.REGTYPE),
        ("symbolic", tarfile.SYMTYPE),
    ],
)
def test_volume_snapshot_rejects_paths_and_links_before_modifying_local_files(
    preview_reference: dict[str, Any], monkeypatch: pytest.MonkeyPatch, name: str, kind: bytes
) -> None:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        item = tarfile.TarInfo(name)
        item.type = kind
        archive.addfile(item)
    monkeypatch.setattr(preview_storage, "present", lambda value: True)
    monkeypatch.setattr(preview_storage, "verify", lambda value: None)
    monkeypatch.setattr(preview_storage, "helper", lambda *args, **kwargs: stream.getvalue())
    monkeypatch.setattr(preview_storage, "private_directory", lambda path: path.mkdir(parents=True))
    target = Path(preview_reference["directory"]) / "private/retained.txt"
    target.write_text("synthetic retained")
    with pytest.raises(preview_state.PreviewError):
        preview_storage.snapshot(preview_reference)
    assert target.read_text() == "synthetic retained"


def test_missing_private_files_do_not_delete_the_retained_copy(
    preview_reference: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w"):
        pass
    monkeypatch.setattr(preview_storage, "present", lambda value: True)
    monkeypatch.setattr(preview_storage, "verify", lambda value: None)
    monkeypatch.setattr(preview_storage, "helper", lambda *args, **kwargs: stream.getvalue())
    monkeypatch.setattr(preview_storage, "private_directory", lambda path: path.mkdir(parents=True))
    target = Path(preview_reference["directory"]) / "private/retained.txt"
    target.write_text("synthetic retained")
    with pytest.raises(preview_state.PreviewError, match="Faltan"):
        preview_storage.snapshot(preview_reference)
    assert target.is_file()
