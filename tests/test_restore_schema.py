from typing import Any

from scripts import backup_restore


def test_OP_RE_013_restore_text_cast_equivalence(monkeypatch: Any) -> None:
    original = (
        "CHECK (((channel)::text = ANY ((ARRAY['web'::character varying, "
        "'api'::character varying])::text[])))"
    )
    restored = (
        "CHECK (((channel)::text = ANY (ARRAY[('web'::character varying)::text, "
        "('api'::character varying)::text])))"
    )

    def compare(text: str) -> dict[str, str]:
        monkeypatch.setattr(backup_restore, "query", lambda *args: text)
        return backup_restore.schema_snapshot("podman", "test_synthetic")

    assert compare(original)["constraints"] == compare(restored)["constraints"]
    assert (
        compare(original)["constraints"]
        != compare(restored.replace("'api'", "'unauthorized'"))["constraints"]
    )
    assert (
        compare("CHECK (a AND (b OR c))")["constraints"]
        != compare("CHECK ((a AND b) OR c)")["constraints"]
    )
