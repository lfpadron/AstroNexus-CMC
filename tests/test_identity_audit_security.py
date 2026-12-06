import json
from typing import Any
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.identity.audit import security_event
from django.db import DatabaseError, connection, transaction

from tests.test_identity_directory import administrator
from tests.test_identity_foundation import institution
from tests.test_identity_portal_mutations import private_capture  # noqa: F401

pytestmark = pytest.mark.django_db


def test_LOG_django_handlers_use_only_metadata_formatter() -> None:
    import subprocess
    import sys

    # pytest installs its own capture handlers. Inspect the actual application process,
    # including exception logging, without replacing or filtering any configured handler.
    code = """
import logging
for name in ['django.request', 'django.server']:
    try:
        raise ValueError('synthetic-sensitive-marker')
    except ValueError:
        logging.getLogger(name).exception('synthetic-sensitive-marker')
"""
    result = subprocess.run(
        [sys.executable, "backend/manage.py", "shell", "--no-imports", "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "synthetic-sensitive-marker" not in result.stdout + result.stderr
    records = [json.loads(line) for line in result.stderr.splitlines()]
    assert len(records) == 2
    assert all(row["event"] == "technical_log" for row in records)


def test_AUDIT_security_actor_entity_institution_are_bound_in_direct_postgresql(
    django_capture_on_commit_callbacks: Any,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    other = institution()
    valid = {
        "event_type": "security.login.succeeded",
        "actor_id": context.actor_id,
        "entity_type": "user",
        "entity_id": context.actor_id,
        "institution_id": context.institution_id,
    }
    for overrides in [
        {"entity_id": uuid4()},
        {"institution_id": other.id},
        {"actor_id": None},
        {"entity_type": "system"},
        {
            "event_type": "security.login.failed",
            "actor_id": None,
            "entity_id": None,
            "entity_type": "system",
        },
    ]:
        row = {**valid, **overrides}
        with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO audit_auditevent "
                "(id,timestamp,event_type,actor_id,entity_type,entity_id,"
                "institution_id,correlation_id,channel,metadata) "
                "VALUES (%s,clock_timestamp(),%s,%s,%s,%s,%s,%s,'web',%s)",
                [
                    uuid4(),
                    row["event_type"],
                    row["actor_id"],
                    row["entity_type"],
                    row["entity_id"],
                    row["institution_id"],
                    uuid4(),
                    json.dumps({"outcome": "success"}),
                ],
            )
    security_event(
        "login.succeeded",
        successful=True,
        actor_id=context.actor_id,
        institution_id=context.institution_id,
    )
    security_event("login.failed")
    assert AuditEvent.objects.filter(
        event_type="security.login.succeeded", actor_id=context.actor_id
    ).exists()
    assert AuditEvent.objects.filter(
        event_type="security.login.failed", actor_id__isnull=True
    ).exists()
