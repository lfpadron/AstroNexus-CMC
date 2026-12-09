"""Private initial-credential export: confinement, metadata and no MFA material."""

import csv
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from scripts import preview_state
from scripts import show_demo_users as credentials


def fixture(root: Path, users: Any) -> Path:
    directory = root / ".cache/document-demo/f3_demo_synthetic"
    directory.mkdir(parents=True)
    (root / ".cache/f3-active-demo.json").write_text(
        json.dumps({"database": "f3_demo_synthetic", "directory": str(directory)})
    )
    (directory / "browser-document-fixture.json").write_text(json.dumps({"users": users}))
    return directory


def user(**values: Any) -> dict[str, Any]:
    return {"email": "owner@example.test", "password": "SyntheticOnly9", **values}


@pytest.mark.parametrize(
    "users",
    [
        None,
        {},
        [],
        {"unknown": user()},
        {"owner": None},
        {"owner": user(email="real@example.org")},
        {"owner": user(password="")},
        {"owner": user(password="line\nbreak")},
    ],
)
def test_export_rejects_invalid_or_non_synthetic_users(tmp_path: Path, users: Any) -> None:
    fixture(tmp_path, users)
    with pytest.raises(ValueError):
        credentials.load_users(tmp_path)


def test_legacy_source_is_confined(tmp_path: Path) -> None:
    fixture(tmp_path, {"owner": user()})
    assert len(credentials.load_users(tmp_path)) == 1
    pointer = tmp_path / ".cache/f3-active-demo.json"
    pointer.write_text(json.dumps({"database": "astronexus_cmc", "directory": str(tmp_path)}))
    with pytest.raises(ValueError):
        credentials.load_users(tmp_path)


def test_active_preview_takes_precedence_and_invalid_reference_never_falls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = fixture(tmp_path, {"cleaner": user(initial_roles=["SERVICE_STAFF"])})
    pointer = tmp_path / ".cache/preview/active.json"
    pointer.parent.mkdir()
    pointer.write_text("{}")
    monkeypatch.setattr(
        preview_state,
        "reference",
        lambda path: {
            "directory": str(directory),
            "instance_id": "synthetic",
            "origin": "http://127.0.0.1:8080",
        },
    )
    assert credentials.load_users(tmp_path)["cleaner"]["preview_instance"] == "synthetic"

    def fail(path: Path) -> Any:
        raise preview_state.PreviewError("invalid")

    monkeypatch.setattr(preview_state, "reference", fail)
    with pytest.raises(preview_state.PreviewError):
        credentials.load_users(tmp_path)


@pytest.mark.parametrize("integrated", [False, True])
def test_csv_preserves_initial_password_and_never_includes_token_or_mfa_seed(
    tmp_path: Path, integrated: bool
) -> None:
    users = {"owner": user(secret="NOT-A-REAL-SEED", token="NOT-A-REAL-TOKEN")}
    if integrated:
        users["owner"].update(
            preview_instance="synthetic",
            initial_roles=["OWNER"],
            scenario="Lectura explícita",
            validity_note="Vigente al preparar",
        )
    target = credentials.export_users(users, tmp_path)
    data = target.read_text(encoding="utf-8-sig")
    rows = list(csv.reader(data.splitlines(), delimiter=credentials.csv_delimiter()))
    assert rows[1][2] == users["owner"]["password"]
    assert "NOT-A-REAL-SEED" not in data and "NOT-A-REAL-TOKEN" not in data
    assert len(rows[0]) == (9 if integrated else 6)
    assert target != credentials.export_users(users, tmp_path)


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@", " ="])
def test_csv_refuses_formula_without_modifying_password(tmp_path: Path, prefix: str) -> None:
    with pytest.raises(ValueError):
        credentials.export_users({"owner": user(password=prefix + "formula")}, tmp_path)


def test_role_and_mfa_notes_describe_initial_scenario_without_seed(capsys: Any) -> None:
    users = {
        label: user(secret="PRIVATE-UNIT-SEED")
        for label in ("admin", "reserve", "activation", "suspended", "outsider")
    }
    rows = credentials.user_rows(users)
    assert all("PRIVATE-UNIT-SEED" not in str(row) for row in rows)
    credentials.display_users(users)
    assert "PRIVATE-UNIT-SEED" not in capsys.readouterr().out
    users["admin"].update(preview_instance="synthetic", preview_origin="http://127.0.0.1:8080")
    credentials.display_users(users)
    assert "Preview 0.1" in capsys.readouterr().out


@pytest.mark.parametrize("mode", ["csv", "display", "missing", "export-error"])
def test_credential_cli_has_clear_results_without_database_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any, mode: str
) -> None:
    users = {"owner": user(preview_instance="synthetic", preview_origin="http://127.0.0.1:8080")}

    def load(root: Path) -> Any:
        if mode == "missing":
            raise ValueError("private internal detail")
        return users

    def export(values: Any) -> Path:
        if mode == "export-error":
            raise OSError("private internal detail")
        return tmp_path / "private.csv"

    monkeypatch.setattr(credentials, "load_users", load)
    monkeypatch.setattr(credentials, "export_users", export)
    monkeypatch.setattr(sys, "argv", ["show-demo-users", *([] if mode == "display" else ["--csv"])])
    assert credentials.main() == (1 if mode in {"missing", "export-error"} else 0)
    output = capsys.readouterr()
    assert "private internal detail" not in output.out + output.err
