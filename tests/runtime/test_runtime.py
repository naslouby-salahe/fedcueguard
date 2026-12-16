import hashlib
import itertools
import os
import stat
import time
from pathlib import Path
from typing import cast

import pytest
from pydantic import field_serializer
from pydantic_core import PydanticSerializationError
from structlog.testing import capture_logs

from fedcueguard.datasets.programs import VerifiedData
from fedcueguard.paths import run_log_directory
from fedcueguard.runtime.logs import configure_logging, stage, step, tracked
from fedcueguard.runtime.storage import file_digest, write_record
from fedcueguard.types import (
    DatasetName,
    FedCueGuardError,
    FrozenRecord,
    ItemCount,
    LogEvent,
    LogField,
    OperationName,
)
from tests.support.workspace import write_runtime_config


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


class _Note(FrozenRecord):
    dataset: DatasetName


class _Unserializable(FrozenRecord):
    dataset: DatasetName

    @field_serializer("dataset")
    def refuse(self, _value: DatasetName) -> DatasetName:
        raise ValueError("cannot serialize")


def test_file_digest_is_the_sha256_of_the_bytes(tmp_path: Path) -> None:
    target = tmp_path / "payload"
    target.write_bytes(b"abc")
    assert file_digest(target) == hashlib.sha256(b"abc").hexdigest()


def test_record_is_written_into_a_new_directory(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "note.json"
    write_record(target, _Note(dataset=DatasetName("first")))
    assert _Note.model_validate_json(target.read_bytes()).dataset == "first"
    assert list(target.parent.iterdir()) == [target]


def test_failed_write_keeps_the_previous_record_and_leaves_no_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "records" / "note.json"
    write_record(target, _Note(dataset=DatasetName("first")))

    def refuse(_source: Path, _target: Path) -> Path:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "replace", refuse)
    second = _Note(dataset=DatasetName("second"))
    with pytest.raises(OSError, match="disk full"):
        write_record(target, second)
    assert _Note.model_validate_json(target.read_bytes()).dataset == "first"
    assert list(target.parent.iterdir()) == [target]


def test_record_that_cannot_be_serialized_leaves_nothing_behind(tmp_path: Path) -> None:
    target = tmp_path / "records" / "note.json"
    record = _Unserializable(dataset=DatasetName("first"))
    with pytest.raises(PydanticSerializationError):
        write_record(target, record)
    assert not (tmp_path / "records").exists()


def test_a_step_called_in_a_big_loop_logs_a_sample_not_every_call() -> None:
    @step
    def tick() -> None:
        return None

    with capture_logs() as captured:
        for _ in range(5000):
            tick()
    finished = [
        entry for entry in _events(captured) if entry["event"] == LogEvent.OPERATION_FINISHED
    ]
    calls = [cast("int", entry[LogField.CALLS]) for entry in finished]
    assert calls[:20] == list(range(1, 21))
    assert calls[-1] == 5000
    assert len(finished) < 60


def test_a_failure_is_logged_however_late_in_the_loop_it_happens() -> None:
    @step
    def check(number: int) -> None:
        if number == 4321:
            raise FedCueGuardError("bad record")

    def scan() -> None:
        for number in range(5000):
            check(number)

    with capture_logs() as captured, pytest.raises(FedCueGuardError):
        scan()
    failed = _events(captured)[-1]
    assert (failed["event"], failed[LogField.CALLS]) == (LogEvent.OPERATION_FAILED, 4322)
    assert failed["exc_info"]


def test_progress_is_reported_by_elapsed_time_not_per_item(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_runtime_config(
        "workers: 1\nreport_every_seconds: 10\ncalls_logged_in_full: 20\nhash_code: false\n"
    )
    clock = itertools.count()
    monkeypatch.setattr(time, "perf_counter", lambda: float(next(clock)))
    with capture_logs() as captured:
        assert list(tracked(range(25), ItemCount(25), OperationName("scan"))) == list(range(25))
    done = [entry[LogField.DONE] for entry in _events(captured)]
    assert done == [10, 20, 25]


def test_every_run_keeps_a_full_log_file_while_the_console_stays_quiet(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    _quiet()
    _double(1)
    console = capsys.readouterr().err
    run_log = max(run_log_directory().glob("*.jsonl"))
    kept = run_log.read_text(encoding="utf-8")
    assert "_quiet" in kept
    assert "_double" in kept
    assert "_quiet" not in console
    assert "_double" in console


def test_the_number_of_calls_logged_in_full_comes_from_configuration() -> None:
    @step
    def tick() -> None:
        return None

    write_runtime_config(
        "workers: 1\nreport_every_seconds: 5\ncalls_logged_in_full: 2\nhash_code: false\n"
    )
    with capture_logs() as captured:
        for _ in range(9):
            tick()
    finished = [
        entry for entry in _events(captured) if entry["event"] == LogEvent.OPERATION_FINISHED
    ]
    assert len(finished) == 2


def test_written_records_follow_the_usual_file_permissions() -> None:
    previous = os.umask(0o022)
    try:
        target = Path("results") / "record.json"
        write_record(target, VerifiedData(dataset=DatasetName("sample"), files=()))
    finally:
        _ = os.umask(previous)
    assert stat.S_IMODE(target.stat().st_mode) == 0o644
    assert list(target.parent.iterdir()) == [target]
