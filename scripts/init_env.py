"""Generate local-only secrets without overwriting existing configuration."""

import secrets
from pathlib import Path


def initialize(root: Path) -> bool:
    target = root / ".env"
    if target.exists():
        return False
    text = (root / ".env.example").read_text(encoding="utf-8")
    for name in (
        "DJANGO_SECRET_KEY",
        "DATABASE_PASSWORD",
        "DATABASE_MIGRATION_PASSWORD",
        "POSTGRES_PASSWORD",
    ):
        text = text.replace(f"{name}=\n", f"{name}={secrets.token_urlsafe(48)}\n")
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
    return True


if __name__ == "__main__":
    created = initialize(Path(__file__).resolve().parents[1])
    print("Local .env created" if created else "Existing .env preserved")
