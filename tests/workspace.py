import hashlib

import pytest
import torch

from fedcueguard.config import data_config, design_config, runtime_settings
from fedcueguard.paths import data_config_path, development_file, runtime_config_path
from fedcueguard.types import DatasetName, FileName

DATASET = DatasetName("sample")
PAYLOAD = b"paired telemetry"
RUNTIME = "workers: 4\nreport_every_seconds: 3600\ncalls_logged_in_full: 20\n"


def reload_configuration() -> None:
    for accessor in (runtime_settings, data_config, design_config):
        accessor.cache_clear()


def write_runtime_config(text: str = RUNTIME) -> None:
    config = runtime_config_path()
    config.parent.mkdir(exist_ok=True)
    config.write_text(text, encoding="utf-8")
    reload_configuration()


def build_workspace(*names: str, payload: bytes = PAYLOAD) -> None:
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    entries = "".join(f"  - name: {name}\n    sha256: {digest}\n" for name in names)
    data_config_path().write_text(
        f"dataset: {DATASET}\ndevelopment_files:\n{entries}", encoding="utf-8"
    )
    reload_configuration()
    for name in names:
        target = development_file(DATASET, FileName(name))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)


GPU_NAME = "Test GPU"
_real_ones = torch.ones


def _host_ones(size: tuple[int, int], device: str) -> torch.Tensor:
    _ = device
    return _real_ones(size)


def _available() -> bool:
    return True


def _name() -> str:
    return GPU_NAME


def fake_cuda(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(torch.cuda, "is_available", _available)
    monkeypatch.setattr(torch.cuda, "get_device_name", _name)
    monkeypatch.setattr(torch, "ones", _host_ones)
