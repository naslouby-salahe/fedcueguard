import os
from datetime import datetime
from pathlib import Path

from fedcueguard.config import study_config
from fedcueguard.types import (
    ArtifactName,
    CachedStage,
    DataIntegrityError,
    DirectoryName,
    FileDigest,
    FileName,
    LogFileFormat,
    PreparedTable,
    ReservedPrefix,
    Rotation,
    SciencePackage,
    SourcePattern,
)


def screen_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.SCREEN_REPORT


def teaching_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.TEACHING_REPORT


def evaluation_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.EVALUATION_REPORT


def exchange_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.EXCHANGE_REPORT


def compact_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.COMPACT_REPORT


def release_directory(rotation: Rotation) -> Path:
    name = SourcePattern.RELEASE.format(seed=rotation.seed, recipient=rotation.recipient)
    return Path(DirectoryName.OUTPUTS) / DirectoryName.RELEASES / name


def feedback_path(rotation: Rotation) -> Path:
    name = SourcePattern.CACHED.format(key=release_directory(rotation).name)
    return Path(DirectoryName.OUTPUTS) / DirectoryName.FEEDBACK / name


def detector_path(directory: Path) -> Path:
    return directory / ArtifactName.DETECTOR_FILE


def manifest_path(directory: Path) -> Path:
    return directory / ArtifactName.RELEASE_MANIFEST


def forest_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.FOREST_REPORT


def attribution_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.ATTRIBUTION_REPORT


def result_path(name: ArtifactName) -> Path:
    return Path(DirectoryName.RESULTS) / name


def cost_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.COST_REPORT


def enrichment_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.ENRICHMENT_REPORT


def subset_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.SUBSET_REPORT


def sensitivity_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.SENSITIVITY_REPORT


def uncertainty_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.UNCERTAINTY_REPORT


def guard_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.GUARD_REPORT


def fault_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.FAULT_REPORT


def federated_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.FEDERATED_REPORT


def budget_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.BUDGET_REPORT


def split_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.SPLIT_REPORT


def doctor_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.DOCTOR_REPORT


def partial_path(target: Path) -> Path:
    return target.with_name(f"{target.name}.{os.getpid()}{ArtifactName.PARTIAL_SUFFIX}")


def cached_result_path(kind: CachedStage, key: FileDigest) -> Path:
    name = SourcePattern.CACHED.format(key=key)
    return Path(DirectoryName.OUTPUTS) / DirectoryName.CACHE / kind / name


def cached_array_path(kind: CachedStage, key: FileDigest) -> Path:
    name = SourcePattern.CACHED_ARRAY.format(key=key)
    return Path(DirectoryName.OUTPUTS) / DirectoryName.CACHE / kind / name


def package_root() -> Path:
    return Path(__file__).parent


def source_files(package: SciencePackage) -> dict[FileName, Path]:
    root = package_root()
    modules = (root / SourcePattern.TYPES, *sorted((root / package).rglob(SourcePattern.PYTHON)))
    return {FileName(module.relative_to(root).as_posix()): module for module in modules}


def run_log_directory() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.LOGS


def run_log_path(started: datetime) -> Path:
    return run_log_directory() / started.strftime(LogFileFormat.RUN_STAMP)


def _data_file(area: DirectoryName, name: FileName) -> Path:
    root = Path(DirectoryName.DATA) / area
    target = root / study_config().dataset / name
    escapes = Path(os.path.normpath(target)) != target or target.parent.parent != root
    reserved = any(
        candidate.name.lower().startswith(ReservedPrefix.SEALED)
        for candidate in (target, target.resolve())
    )
    if escapes or reserved:
        raise DataIntegrityError(f"Refused to open a reserved or nested data file: {target}")
    return target


def development_file(name: FileName) -> Path:
    return _data_file(DirectoryName.RAW, name)


def prepared_file(table: PreparedTable) -> Path:
    return _data_file(DirectoryName.PREPARED, FileName(table))


def git_file(name: FileName) -> Path:
    return Path(DirectoryName.GIT) / name


def every_source_file() -> dict[FileName, Path]:
    root = package_root()
    return {
        FileName(module.relative_to(root).as_posix()): module
        for module in sorted(root.rglob(SourcePattern.PYTHON))
    }
