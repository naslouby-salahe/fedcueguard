from pathlib import Path

import pytest
from pydantic import ValidationError

from fedcueguard.config import DataConfig, RuntimeSettings, load_config, runtime_settings
from fedcueguard.datasets import verify_development_data
from fedcueguard.paths import data_config_path, development_file, runtime_config_path
from fedcueguard.types import (
    ConfigurationError,
    DataIntegrityError,
    DatasetName,
    FileName,
)
from tests.architecture.source_index import REPOSITORY_ROOT
from tests.workspace import DATASET, build_workspace, write_runtime_config


def _verify() -> None:
    verify_development_data(load_config(data_config_path(), DataConfig))


def test_files_matching_their_digests_are_accepted() -> None:
    build_workspace("dev_a.npz", "dev_b.npz")
    _verify()


def test_changed_bytes_are_rejected() -> None:
    build_workspace("dev.npz", payload=b"changed")
    with pytest.raises(DataIntegrityError, match="Digest mismatch"):
        _verify()


def test_absent_file_is_rejected() -> None:
    build_workspace("dev.npz")
    development_file(DATASET, FileName("dev.npz")).unlink()
    with pytest.raises(DataIntegrityError, match="missing"):
        _verify()


@pytest.mark.parametrize(
    "name",
    [
        "sealed_windows.npz",
        "../sealed_windows.npz",
        "x/../sealed_windows.npz",
        "a/b.npz",
        "..",
        "/etc/hosts",
    ],
)
def test_sealed_or_escaping_file_names_are_refused(name: str) -> None:
    with pytest.raises(DataIntegrityError, match="Refused"):
        development_file(DATASET, FileName(name))


@pytest.mark.parametrize("dataset", ["../elsewhere", "a/b", ".."])
def test_dataset_names_cannot_leave_the_raw_data_directory(dataset: str) -> None:
    with pytest.raises(DataIntegrityError, match="Refused"):
        development_file(DatasetName(dataset), FileName("dev.npz"))


def test_valid_configuration_loads_as_a_frozen_record() -> None:
    build_workspace("dev.npz")
    config = load_config(data_config_path(), DataConfig)
    assert config.dataset == DATASET
    with pytest.raises(ValidationError):
        config.dataset = DatasetName("other")


@pytest.mark.parametrize(
    "text",
    [
        "dataset: sample\n",
        "dataset: sample\ndevelopment_files: []\n",
        "dataset: sample\ndevelopment_files: [{name: a, sha256: b}]\nextra: 1\n",
        ": :\n",
    ],
)
def test_incomplete_unknown_or_unparsable_configuration_is_rejected(text: str) -> None:
    data_config_path().parent.mkdir(exist_ok=True)
    data_config_path().write_text(text, encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_config(data_config_path(), DataConfig)


def test_missing_configuration_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        load_config(data_config_path(), DataConfig)


@pytest.mark.parametrize(
    "text",
    [
        "workers: 0\nreport_every_seconds: 5\ncalls_logged_in_full: 20\n",
        "workers: 4\nreport_every_seconds: 0\ncalls_logged_in_full: 20\n",
        "workers: 4\nreport_every_seconds: 5\n",
        "workers: 4\nreport_every_seconds: 5\ncalls_logged_in_full: 20\nextra: 1\n",
    ],
)
def test_unusable_runtime_settings_are_rejected(text: str) -> None:
    write_runtime_config(text)
    with pytest.raises(ConfigurationError):
        runtime_settings()


@pytest.mark.parametrize(
    ("path", "model"),
    [(data_config_path(), DataConfig), (runtime_config_path(), RuntimeSettings)],
)
def test_the_committed_configuration_files_are_valid(
    path: Path, model: type[DataConfig | RuntimeSettings]
) -> None:
    assert load_config(REPOSITORY_ROOT / path, model)
