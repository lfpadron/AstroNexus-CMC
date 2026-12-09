"""Unique run directories keep prior validation artifacts immutable."""

import os
import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = os.environ.get("ASTRONEXUS_EVIDENCE_RUN") or (
    datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
)


def evidence_path(name: str, *, output: bool = False) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", RUN_ID):
        raise ValueError("Invalid evidence run identifier")
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts or relative.drive:
        raise ValueError("Evidence path must remain inside the current run")
    phase = os.environ.get("ASTRONEXUS_EVIDENCE_PHASE", "F3.1")
    if phase not in {"F3", "F3.1"}:
        raise ValueError("Invalid evidence phase")
    path = ROOT / ("outputs" if output else "reports") / phase / "runs" / RUN_ID / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
