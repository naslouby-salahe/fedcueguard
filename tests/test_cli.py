import subprocess
import sys

import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app, main
from fedcueguard.config import study_config_path
from fedcueguard.paths import (
    doctor_report_path,
)
from fedcueguard.types import (
    AcceleratorError,
    ConfigurationError,
    DataIntegrityError,
    LogEvent,
    PreparedTable,
)
from tests.support.tables import prepared_path
from tests.support.workspace import reload_configuration, write_runtime_config

DEBUG_LINE = '"level": "debug"'


def _remove_study_config() -> None:
    study_config_path().unlink()
    reload_configuration()


def test_doctor_verifies_the_data_and_writes_its_report() -> None:
    result = CliRunner().invoke(app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert LogEvent.OPERATION_FINISHED in result.output
    assert doctor_report_path().is_file()


def test_debug_steps_are_logged_only_when_asked_for() -> None:
    quiet = CliRunner().invoke(app, ["doctor"])
    verbose = CliRunner().invoke(app, ["--verbosity", "debug", "doctor"])
    assert DEBUG_LINE not in quiet.output
    assert DEBUG_LINE in verbose.output


def test_every_command_ends_with_a_resource_summary() -> None:
    result = CliRunner().invoke(app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert LogEvent.RESOURCE_SUMMARY in result.output


def test_doctor_stops_when_cuda_does_not_work(monkeypatch: pytest.MonkeyPatch) -> None:
    import torch

    def unavailable() -> bool:
        return False

    monkeypatch.setattr(torch.cuda, "is_available", unavailable)
    result = CliRunner().invoke(app, ["doctor"])
    assert isinstance(result.exception, AcceleratorError)
    assert not doctor_report_path().exists()


def test_doctor_surfaces_a_domain_failure_without_writing_a_report() -> None:
    prepared_path(PreparedTable.HASHES).unlink()
    result = CliRunner().invoke(app, ["doctor"])
    assert isinstance(result.exception, DataIntegrityError)
    assert LogEvent.OPERATION_FAILED in result.output
    assert not doctor_report_path().exists()


def test_main_ends_a_failed_run_with_one_readable_line(monkeypatch: pytest.MonkeyPatch) -> None:
    _remove_study_config()
    monkeypatch.setattr(sys, "argv", ["fedcueguard", "doctor"])
    with pytest.raises(SystemExit, match=r"ConfigurationError: Invalid configuration"):
        main()


def test_an_invalid_runtime_file_is_named_in_the_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    write_runtime_config("workers: 0\n")
    monkeypatch.setattr(sys, "argv", ["fedcueguard", "doctor"])
    with pytest.raises(SystemExit, match=r"runtime\.yaml"):
        main()


def test_a_broken_configuration_file_stops_a_run_before_any_work() -> None:
    study_config_path().write_text("contract: nothing\n", encoding="utf-8")
    reload_configuration()
    result = CliRunner().invoke(app, ["doctor"])
    assert isinstance(result.exception, ConfigurationError)
    assert LogEvent.OPERATION_FAILED in result.output
    assert "verify_development_data" not in result.output
    assert not doctor_report_path().exists()


def test_commands_start_without_loading_torch() -> None:
    probe = "import sys, fedcueguard.cli; sys.exit('torch' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", probe], check=False).returncode == 0


def test_help_focuses_on_program_release_and_keeps_archived_commands_callable() -> None:
    runner = CliRunner()
    help_text = runner.invoke(app, ["--help"])
    assert help_text.exit_code == 0
    assert all(name in help_text.output for name in ("prepare", "release", "predict", "residual"))
    assert all(
        name in help_text.output for name in ("forests", "federated", "generalization", "external")
    )
    assert "perturbations" not in help_text.output
    assert runner.invoke(app, ["perturbations", "--help"]).exit_code == 0
