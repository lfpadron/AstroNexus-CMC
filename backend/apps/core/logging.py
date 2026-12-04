"""Metadata-only technical logs. Never serialize messages, requests or exceptions."""

import json
import logging
from datetime import UTC, datetime

from apps.core.middleware import correlation_id


class SafeJSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "event": "technical_log",
                "correlation_id": correlation_id.get(),
                "status_code": getattr(record, "status_code", None),
            }
        )
