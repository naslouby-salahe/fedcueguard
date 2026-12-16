import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app, main
from fedcueguard.paths import doctor_report_path
from fedcueguard.types import ConfigurationError, ExitStatus, LogEvent
from tests.workspace import build_workspace

DEBUG_LINE = '"level": "debug"'


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


def test_doctor_verifies_the_data_and_writes_its_report() -> None:
    build_workspace("dev.npz")
    result = CliRunner().invoke(app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert LogEvent.OPERATION_FINISHED in result.output
    assert doctor_report_path().is_file()


def test_debug_steps_are_logged_only_when_asked_for() -> None:
    build_workspace("dev.npz")
    quiet = CliRunner().invoke(app, ["doctor"])
    verbose = CliRunner().invoke(app, ["--verbosity", "debug", "doctor"])
    assert DEBUG_LINE not in quiet.output
    assert DEBUG_LINE in verbose.output


def test_every_command_ends_with_a_resource_summary() -> None:
    build_workspace("dev.npz")
    result = CliRunner().invoke(app, ["doctor", "--compute", "light"])
    assert result.exit_code == 0, result.output
    assert LogEvent.RESOURCE_SUMMARY in result.output


def test_doctor_surfaces_a_domain_failure_without_writing_a_report() -> None:
    result = CliRunner().invoke(app, ["doctor"])
    assert isinstance(result.exception, ConfigurationError)
    assert LogEvent.OPERATION_FAILED in result.output
    assert not doctor_report_path().exists()


def test_main_maps_a_domain_failure_to_the_failure_status(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["fedcueguard", "doctor"])
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == ExitStatus.FAILURE
