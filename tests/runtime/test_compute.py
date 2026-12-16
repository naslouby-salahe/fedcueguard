import threading
import time
from typing import cast

import psutil
import pynvml
import pytest
from structlog.testing import capture_logs

from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.resources import monitored_resources
from fedcueguard.types import (
    FedCueGuardError,
    ItemCount,
    LogEvent,
    LogField,
    OperationName,
)
from tests.support.workspace import runtime_text, write_runtime_config

LABEL = OperationName("work")
GIBIBYTE = 1024**3


class _Reading:
    gpu: int = 73
    used: int = 3 * GIBIBYTE


def _events(captured: object, event: LogEvent) -> list[dict[str, object]]:
    return [entry for entry in cast("list[dict[str, object]]", captured) if entry["event"] == event]


def _no_op() -> None:
    return None


def _device(_index: int) -> object:
    return object()


def _reading(_handle: object) -> _Reading:
    return _Reading()


@pytest.fixture
def fake_gpu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pynvml, "nvmlInit", _no_op)
    monkeypatch.setattr(pynvml, "nvmlShutdown", _no_op)
    monkeypatch.setattr(pynvml, "nvmlDeviceGetHandleByIndex", _device)
    monkeypatch.setattr(pynvml, "nvmlDeviceGetUtilizationRates", _reading)
    monkeypatch.setattr(pynvml, "nvmlDeviceGetMemoryInfo", _reading)


def _settings(workers: int, report_every_seconds: float = 3600) -> None:
    changes = {"workers": workers, "report_every_seconds": report_every_seconds}
    write_runtime_config(runtime_text(changes))


@pytest.mark.parametrize("workers", [1, 8])
def test_results_come_back_in_input_order(workers: int) -> None:
    def square(number: int) -> int:
        time.sleep(0.001 * (number % 3))
        return number * number

    _settings(workers)
    assert in_parallel(square, range(20), LABEL) == tuple(n * n for n in range(20))


def test_several_workers_run_items_at_the_same_time() -> None:
    meeting = threading.Barrier(2, timeout=5)
    _settings(2)
    assert len(in_parallel(lambda _: meeting.wait(), range(2), LABEL)) == 2


def test_one_worker_runs_one_item_at_a_time() -> None:
    running: list[int] = []
    overlaps: list[int] = []

    def work(number: int) -> None:
        running.append(number)
        time.sleep(0.002)
        overlaps.append(len(running))
        running.remove(number)

    _settings(1)
    _ = in_parallel(work, range(5), LABEL)
    assert overlaps == [1] * 5


def test_one_failure_stops_the_queued_work() -> None:
    started: list[int] = []

    def work(number: int) -> None:
        started.append(number)
        if number == 0:
            raise FedCueGuardError("bad item")
        time.sleep(0.01)

    _settings(1)
    with pytest.raises(FedCueGuardError, match="bad item"):
        _ = in_parallel(work, range(200), LABEL)
    assert len(started) < 10


def test_parallel_work_reports_its_progress() -> None:
    with capture_logs() as captured:
        _ = in_parallel(abs, range(8), LABEL)
    (final,) = _events(captured, LogEvent.PROGRESS)
    assert (final[LogField.DONE], final[LogField.TOTAL]) == (ItemCount(8), ItemCount(8))


@pytest.mark.usefixtures("fake_gpu")
def test_a_run_ends_with_its_peak_cpu_memory_and_gpu_use() -> None:
    with capture_logs() as captured, monitored_resources():
        pass
    (summary,) = _events(captured, LogEvent.RESOURCE_SUMMARY)
    assert cast("float", summary[LogField.MEMORY_GIB]) > 0
    assert 0 <= cast("float", summary[LogField.CPU_PERCENT]) <= 100
    assert summary[LogField.GPU_PERCENT] == 73
    assert summary[LogField.GPU_MEMORY_GIB] == 3


@pytest.mark.usefixtures("fake_gpu")
def test_long_runs_are_sampled_along_the_way() -> None:
    _settings(4, report_every_seconds=0.01)
    with capture_logs() as captured, monitored_resources():
        time.sleep(0.1)
    assert len(_events(captured, LogEvent.RESOURCE_SAMPLE)) >= 3


def test_a_machine_without_a_gpu_still_reports_cpu_and_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing() -> None:
        raise pynvml.NVMLError(12)

    monkeypatch.setattr(pynvml, "nvmlInit", missing)
    with capture_logs() as captured, monitored_resources():
        pass
    (summary,) = _events(captured, LogEvent.RESOURCE_SUMMARY)
    assert LogField.MEMORY_GIB in summary
    assert LogField.GPU_PERCENT not in summary


def test_a_vanished_child_process_does_not_stop_the_monitor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def gone(_self: psutil.Process, *, recursive: bool) -> list[psutil.Process]:
        raise psutil.NoSuchProcess(1, msg=f"{recursive}")

    monkeypatch.setattr(psutil.Process, "children", gone)
    with capture_logs() as captured, monitored_resources():
        pass
    assert _events(captured, LogEvent.RESOURCE_UNREADABLE)
    assert _events(captured, LogEvent.RESOURCE_SUMMARY)


def test_the_gpu_library_is_released_even_when_a_reading_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    released: list[ItemCount] = []

    def release() -> None:
        released.append(ItemCount(1))

    def fail(_index: int) -> object:
        raise pynvml.NVMLError(12)

    monkeypatch.setattr(pynvml, "nvmlInit", _no_op)
    monkeypatch.setattr(pynvml, "nvmlShutdown", release)
    monkeypatch.setattr(pynvml, "nvmlDeviceGetHandleByIndex", fail)
    with monitored_resources():
        pass
    assert released
