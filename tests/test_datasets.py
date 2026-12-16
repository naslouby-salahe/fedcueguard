from pathlib import Path

import pytest

from fedcueguard.config import load_data_config
from fedcueguard.datasets import verify_development_data
from fedcueguard.paths import data_config_path, development_file
from fedcueguard.types import DataIntegrityError, DatasetName, FileName
from tests.workspace import DATASET, build_workspace


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


def _verify() -> None:
    verify_development_data(load_data_config(data_config_path()))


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
