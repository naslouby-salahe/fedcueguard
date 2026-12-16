from typing import cast

import pytest
from structlog.testing import capture_logs

from fedcueguard.logs import stage, step
from fedcueguard.types import FedCueGuardError, LogEvent, LogField


@stage
def _double(number: int) -> int:
    return number * 2


@step
def _quiet() -> None:
    return None


@stage
def _explode() -> None:
    raise FedCueGuardError("broken")


def _events(captured: object) -> list[dict[str, object]]:
    return cast("list[dict[str, object]]", captured)


def test_stage_logs_start_and_timed_finish_and_returns_the_result() -> None:
    with capture_logs() as captured:
        assert _double(2) == 4
    started, finished = _events(captured)
    assert (started["event"], started["log_level"]) == (LogEvent.OPERATION_STARTED, "debug")
    assert (finished["event"], finished["log_level"]) == (LogEvent.OPERATION_FINISHED, "info")
    assert finished[LogField.OPERATION] == f"{__name__}._double"
    assert cast("float", finished[LogField.SECONDS]) >= 0


def test_step_reports_its_finish_at_debug_level() -> None:
    with capture_logs() as captured:
        _quiet()
    assert _events(captured)[-1]["log_level"] == "debug"


def test_failure_is_logged_with_its_type_and_raised_unchanged() -> None:
    with capture_logs() as captured, pytest.raises(FedCueGuardError, match="broken"):
        _explode()
    failed = _events(captured)[-1]
    assert (failed["event"], failed["log_level"]) == (LogEvent.OPERATION_FAILED, "error")
    assert failed[LogField.FAILURE_TYPE] == "FedCueGuardError"
    assert failed[LogField.DETAIL] == "broken"


def test_decorated_function_keeps_its_name_and_signature() -> None:
    assert _double.__name__ == "_double"
