from pathlib import Path

import pytest
from pydantic import ValidationError

from fedcueguard.config import load_data_config
from fedcueguard.paths import data_config_path
from fedcueguard.types import ConfigurationError, DatasetName
from tests.workspace import DATASET, build_workspace


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


def test_valid_configuration_loads_as_a_frozen_record() -> None:
    build_workspace("dev.npz")
    config = load_data_config(data_config_path())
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
    data_config_path().parent.mkdir()
    data_config_path().write_text(text, encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_data_config(data_config_path())


def test_missing_configuration_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        load_data_config(data_config_path())
