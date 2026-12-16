from functools import cache
from pathlib import Path
from typing import Annotated

import yaml
from annotated_types import MinLen
from pydantic import ValidationError

from fedcueguard.paths import data_config_path, design_config_path, runtime_config_path
from fedcueguard.types import (
    BlockRows,
    CallCount,
    ColumnIndex,
    ConfigurationError,
    DatasetName,
    FileDigest,
    FileName,
    FrozenRecord,
    IntervalSeconds,
    ItemCount,
    ManifestDigests,
    NormFloor,
    PassingRows,
    PermutationCount,
    Seed,
    Share,
    SpreadFloor,
    TextEncoding,
    TieTolerance,
    WindowCount,
    WorkerCount,
)


class RuntimeSettings(FrozenRecord):
    workers: WorkerCount
    report_every_seconds: IntervalSeconds
    calls_logged_in_full: CallCount


class DevelopmentFile(FrozenRecord):
    name: FileName
    sha256: FileDigest


class DataConfig(FrozenRecord):
    dataset: DatasetName
    development_files: Annotated[tuple[DevelopmentFile, ...], MinLen(1)]


class DataContract(FrozenRecord):
    programs: ItemCount
    benign_programs: ItemCount
    windows_per_program: WindowCount
    panel_lengths_sha256: FileDigest
    windows_sha256: FileDigest
    syscall_totals_sha256: FileDigest


class SplitRules(FrozenRecord):
    similarity: Share
    norm_floor: NormFloor
    block_rows: BlockRows
    training_below: Share
    adaptation_below: Share
    calibration_below: Share


class SenderRules(FrozenRecord):
    cue_column: ColumnIndex
    permutations: PermutationCount
    passing_rows: PassingRows
    stream: Seed
    tie_tolerance: TieTolerance
    spread_floor: SpreadFloor


class DesignConfig(FrozenRecord):
    program_table: FileName
    window_table: FileName
    contract: DataContract
    split: SplitRules
    sender: SenderRules
    expected_manifests: ManifestDigests


def load_config[Record: FrozenRecord](path: Path, model: type[Record]) -> Record:
    try:
        text = path.read_text(encoding=TextEncoding.UTF8)
        return model.model_validate(yaml.safe_load(text))
    except (OSError, yaml.YAMLError, ValidationError) as error:
        raise ConfigurationError(f"Invalid configuration {path}: {error}") from error


@cache
def runtime_settings() -> RuntimeSettings:
    return load_config(runtime_config_path(), RuntimeSettings)


@cache
def data_config() -> DataConfig:
    return load_config(data_config_path(), DataConfig)


@cache
def design_config() -> DesignConfig:
    return load_config(design_config_path(), DesignConfig)
