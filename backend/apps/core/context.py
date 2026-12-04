import json
from pathlib import Path

from django.http import HttpRequest


def institution(request: HttpRequest) -> dict[str, str]:
    config = json.loads(
        (Path(__file__).resolve().parents[3] / "institution.json").read_text("utf-8")
    )
    return {"institution_name": str(config["name"])}
