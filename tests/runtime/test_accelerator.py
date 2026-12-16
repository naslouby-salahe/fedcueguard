from typing import cast

import pytest
from structlog.testing import capture_logs

from fedcueguard.runtime.accelerator import verify_cuda
from fedcueguard.types import AcceleratorError, LogEvent, LogField
from tests.support.workspace import GPU_NAME


def test_a_working_gpu_is_reported_by_name() -> None:
    with capture_logs() as captured:
        verify_cuda()
    entries = cast("list[dict[str, object]]", captured)
    (verified,) = [entry for entry in entries if entry["event"] == LogEvent.CUDA_VERIFIED]
    assert GPU_NAME in cast("str", verified[LogField.DEVICE])


def test_a_machine_where_pytorch_sees_no_gpu_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    import torch

    def unavailable() -> bool:
        return False

    monkeypatch.setattr(torch.cuda, "is_available", unavailable)
    with pytest.raises(AcceleratorError, match="cannot see"):
        verify_cuda()


def test_a_gpu_that_computes_wrong_results_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    import torch

    def broken(size: tuple[int, int], device: str) -> torch.Tensor:
        _ = device
        return torch.zeros(size)

    monkeypatch.setattr(torch, "ones", broken)
    with pytest.raises(AcceleratorError, match="wrong result"):
        verify_cuda()
