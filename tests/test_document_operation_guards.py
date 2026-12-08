"""Resource denial, parser failures and attempted-scan audit retention."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from apps.documents import parsing
from apps.file_security.models import FileScanResult
from apps.tickets import attachments
from django.core.exceptions import ValidationError

from scripts import antimalware
from tests.document_helpers import document_world
from tests.test_ticket_attachments import synthetic_image
from tests.ticket_helpers import new_ticket


@pytest.mark.parametrize("action", ["start", "update"])
def test_F3_AV_OPS_001_insufficient_resources_never_start_container(action, monkeypatch):
    monkeypatch.setattr(antimalware, "resources", lambda: {"sufficient": False})
    launch = Mock(side_effect=AssertionError("No container may start without margin"))
    monkeypatch.setattr(antimalware, "compose", launch)
    result = antimalware.operate(action)
    assert result["status"] == "BLOCKED" and not result["persistent_schedule"]
    launch.assert_not_called()


@pytest.mark.parametrize("action,return_code", [("start", 0), ("update", 1), ("stop", 0)])
def test_F3_AV_OPS_UNIT_002_explicit_provider_status(action, return_code, monkeypatch):
    monkeypatch.setattr(antimalware, "resources", lambda: {"sufficient": True})
    commands = []
    monkeypatch.setattr(antimalware, "compose", lambda args: commands.append(args) or return_code)
    result = antimalware.operate(action)
    assert result["status"] == ("PASS" if return_code == 0 else "FAIL")
    assert commands and not any("down" in args or "prune" in args for args in commands)


@pytest.mark.parametrize(
    "case", ["unavailable", "invalid_json", "oversized_output", "bad_contract", "memory_limit"]
)
def test_F3_FILE_RESOURCE_001_parser_failure_never_authorizes_bytes(case, monkeypatch):
    child = Mock(pid=1, returncode=0)
    child.communicate.return_value = (
        {
            "invalid_json": b"invalid",
            "oversized_output": b"x" * 700001,
            "bad_contract": b'{"valid":"true"}',
        }.get(case, b'{"valid":true}'),
        b"",
    )
    launcher = Mock(side_effect=OSError) if case == "unavailable" else Mock(return_value=child)
    monkeypatch.setattr(parsing.subprocess, "Popen", launcher)
    monkeypatch.setattr(
        parsing.psutil,
        "Process",
        lambda pid: SimpleNamespace(
            memory_info=lambda: SimpleNamespace(
                rss=parsing.MAX_RSS + 1 if case == "memory_limit" else 1
            )
        ),
    )
    result = parsing.parse_file(b"synthetic", "PDF", extract=True)
    assert result["valid"] is False
    if case == "memory_limit":
        child.kill.assert_called_once()
        assert result["diagnostic"] == "PARSER_RESOURCE_LIMIT"


@pytest.mark.django_db
def test_F3_AV_F2_001_unavailable_ticket_scan_retained_without_publication(settings, tmp_path):
    world = document_world(settings, tmp_path)
    ticket = new_ticket(world)
    settings.TICKETS_SYNTHETIC_UPLOADS = False
    with pytest.raises(ValidationError):
        attachments.stage_files(
            world.owner,
            ticket.id,
            [("synthetic.png", synthetic_image(), "image/png")],
            visibility="REQUESTER_VISIBLE",
        )
    result = FileScanResult.objects.get(institution_id=world.institution.id)
    assert result.result == "UNAVAILABLE" and result.actor_id == world.owner.actor_id
    assert not ticket.attachments.exists()
