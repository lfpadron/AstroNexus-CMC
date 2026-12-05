import io
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings


def test_RE_UI_demo_server_local_adapter() -> None:
    with patch("apps.real_estate.management.commands.run_catalog_demo.run") as server:
        call_command("run_catalog_demo", stdout=io.StringIO())
        assert server.call_args.args[:2] == ("127.0.0.1", 8000)
        assert server.call_args.kwargs == {"threading": True}
    with pytest.raises(CommandError):
        call_command("run_catalog_demo", "--port", "80")
    with override_settings(CATALOG_DEMO_ENABLED=False), pytest.raises(CommandError):
        call_command("run_catalog_demo")
