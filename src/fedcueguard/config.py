from functools import cache
from pathlib import Path
from typing import Annotated

import yaml
from annotated_types import Ge, Gt, MinLen
from pydantic import ValidationError

from fedcueguard.paths import runtime_config_path
from fedcueguard.types import (
    CallCount,
    ConfigurationError,
    DatasetName,
    DurationSeconds,
    FileDigest,
    FileName,
    FrozenRecord,
    TextEncoding,
    WorkerCount,
)


class RuntimeSettings(FrozenRecord):
    workers: Annotated[WorkerCount, Gt(0)]
    report_every_seconds: Annotated[DurationSeconds, Gt(0)]
    calls_logged_in_full: Annotated[CallCount, Ge(0)]


class DevelopmentFile(FrozenRecord):
    name: FileName
    sha256: FileDigest


class DataConfig(FrozenRecord):
    dataset: DatasetName
    development_files: Annotated[tuple[DevelopmentFile, ...], MinLen(1)]


def load_config[Record: FrozenRecord](path: Path, model: type[Record]) -> Record:
    try:
        text = path.read_text(encoding=TextEncoding.UTF8)
        return model.model_validate(yaml.safe_load(text))
    except (OSError, yaml.YAMLError, ValidationError) as error:
        raise ConfigurationError(f"Invalid configuration {path}: {error}") from error


@cache
def runtime_settings() -> RuntimeSettings:
    return load_config(runtime_config_path(), RuntimeSettings)
