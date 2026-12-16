import os
from datetime import datetime
from pathlib import Path

from fedcueguard.types import (
    ArtifactName,
    DataIntegrityError,
    DatasetName,
    DirectoryName,
    FileName,
    LogFileFormat,
    ReservedPrefix,
)


def data_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.DATA_CONFIG


def runtime_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.RUNTIME_CONFIG


def design_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.DESIGN_CONFIG


def screen_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / ArtifactName.SCREEN_REPORT


def split_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / ArtifactName.SPLIT_REPORT


def doctor_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / ArtifactName.DOCTOR_REPORT


def run_log_directory() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.LOGS


def run_log_path(started: datetime) -> Path:
    return run_log_directory() / started.strftime(LogFileFormat.RUN_STAMP)


def development_file(dataset: DatasetName, name: FileName) -> Path:
    root = Path(DirectoryName.DATA) / DirectoryName.RAW
    target = root / dataset / name
    escapes = Path(os.path.normpath(target)) != target or target.parent.parent != root
    if escapes or target.name.startswith(ReservedPrefix.SEALED):
        raise DataIntegrityError(f"Refused to open a reserved or nested data file: {target}")
    return target
