import os
from datetime import datetime
from pathlib import Path

from fedcueguard.types import (
    ArtifactName,
    CachedStage,
    DataIntegrityError,
    DatasetName,
    DirectoryName,
    FileDigest,
    FileName,
    LogFileFormat,
    PreparedTable,
    ReservedPrefix,
    SciencePackage,
    SourcePattern,
)


def study_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.STUDY_CONFIG


def runtime_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.RUNTIME_CONFIG


def screen_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.SCREEN_REPORT


def teaching_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.TEACHING_REPORT


def split_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.SPLIT_REPORT


def doctor_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.DOCTOR_REPORT


def partial_path(target: Path) -> Path:
    return target.with_name(f"{target.name}.{os.getpid()}{ArtifactName.PARTIAL_SUFFIX}")


def cached_result_path(kind: CachedStage, key: FileDigest) -> Path:
    name = SourcePattern.CACHED.format(key=key)
    return Path(DirectoryName.OUTPUTS) / DirectoryName.CACHE / kind / name


def package_root() -> Path:
    return Path(__file__).parent


def source_files(package: SciencePackage) -> dict[FileName, Path]:
    root = package_root()
    modules = (root / SourcePattern.TYPES, *sorted((root / package).glob(SourcePattern.PYTHON)))
    return {FileName(module.relative_to(root).as_posix()): module for module in modules}


def run_log_directory() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.LOGS


def run_log_path(started: datetime) -> Path:
    return run_log_directory() / started.strftime(LogFileFormat.RUN_STAMP)


def _data_file(area: DirectoryName, dataset: DatasetName, name: FileName) -> Path:
    root = Path(DirectoryName.DATA) / area
    target = root / dataset / name
    escapes = Path(os.path.normpath(target)) != target or target.parent.parent != root
    if escapes or target.name.startswith(ReservedPrefix.SEALED):
        raise DataIntegrityError(f"Refused to open a reserved or nested data file: {target}")
    return target


def development_file(dataset: DatasetName, name: FileName) -> Path:
    return _data_file(DirectoryName.RAW, dataset, name)


def prepared_file(dataset: DatasetName, table: PreparedTable) -> Path:
    return _data_file(DirectoryName.PREPARED, dataset, FileName(table))
