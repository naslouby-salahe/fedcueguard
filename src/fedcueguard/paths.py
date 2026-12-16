import os
from pathlib import Path

from fedcueguard.types import (
    ArtifactName,
    DataIntegrityError,
    DatasetName,
    DirectoryName,
    FileName,
    ReservedPrefix,
)


def data_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.DATA_CONFIG


def doctor_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / ArtifactName.DOCTOR_REPORT


def development_file(dataset: DatasetName, name: FileName) -> Path:
    root = Path(DirectoryName.DATA) / DirectoryName.RAW
    target = root / dataset / name
    escapes = Path(os.path.normpath(target)) != target or target.parent.parent != root
    if escapes or target.name.startswith(ReservedPrefix.SEALED):
        raise DataIntegrityError(f"Refused to open a reserved or nested data file: {target}")
    return target
