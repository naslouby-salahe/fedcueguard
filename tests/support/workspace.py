from collections.abc import Mapping

import pytest
import yaml

from fedcueguard.config import runtime_config_path, runtime_settings, study_config


def runtime_text(changes: Mapping[str, float] | None = None) -> str:
    settings = {
        "workers": 4,
        "report_every_seconds": 3600,
        "calls_logged_in_full": 20,
        "hash_code": False,
        "kept_run_logs": 100,
    }
    return yaml.safe_dump({**settings, **(changes or {})}, sort_keys=False)


RUNTIME = runtime_text()


def reload_configuration() -> None:
    for accessor in (runtime_settings, study_config):
        accessor.cache_clear()


def write_runtime_config(text: str = RUNTIME) -> None:
    config = runtime_config_path()
    config.parent.mkdir(exist_ok=True)
    config.write_text(text, encoding="utf-8")
    reload_configuration()


GPU_NAME = "Test GPU"


def _available() -> bool:
    return True


def _name() -> str:
    return GPU_NAME


def fake_cuda(monkeypatch: pytest.MonkeyPatch) -> None:
    import torch

    real_ones = torch.ones

    def host_ones(size: tuple[int, int], device: str) -> torch.Tensor:
        _ = device
        return real_ones(size)

    monkeypatch.setattr(torch.cuda, "is_available", _available)
    monkeypatch.setattr(torch.cuda, "get_device_name", _name)
    monkeypatch.setattr(torch, "ones", host_ones)
