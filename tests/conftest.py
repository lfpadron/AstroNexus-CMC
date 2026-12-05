"""Evidence from each invocation is retained; no historical report is overwritten."""

from pathlib import Path

import pytest

from scripts.evidence import evidence_path


def pytest_configure(config: pytest.Config) -> None:
    if not config.option.xmlpath:
        config.option.xmlpath = str(evidence_path("pytest.xml"))
    destinations = [Path(config.option.xmlpath)]
    if not config.option.no_cov:
        for kind, suffix in [("xml", "xml"), ("json", "json")]:
            config.option.cov_report.setdefault(kind, str(evidence_path("coverage." + suffix)))
        destinations.extend(Path(value) for value in config.option.cov_report.values() if value)
    if any(path.exists() for path in destinations):
        raise pytest.UsageError(
            "El informe ya existe. Use un nombre nuevo para preservar la evidencia."
        )
