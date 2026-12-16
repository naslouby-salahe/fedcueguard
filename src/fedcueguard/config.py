from pathlib import Path
from typing import Annotated

import yaml
from annotated_types import MinLen
from pydantic import ValidationError

from fedcueguard.runtime.logs import stage
from fedcueguard.types import (
    ConfigurationError,
    DatasetName,
    FileDigest,
    FileName,
    FrozenRecord,
    TextEncoding,
)


class DevelopmentFile(FrozenRecord):
    name: FileName
    sha256: FileDigest


class DataConfig(FrozenRecord):
    dataset: DatasetName
    development_files: Annotated[tuple[DevelopmentFile, ...], MinLen(1)]


@stage
def load_data_config(path: Path) -> DataConfig:
    try:
        text = path.read_text(encoding=TextEncoding.UTF8)
        return DataConfig.model_validate(yaml.safe_load(text))
    except (OSError, yaml.YAMLError, ValidationError) as error:
        raise ConfigurationError(f"Invalid data configuration {path}: {error}") from error
