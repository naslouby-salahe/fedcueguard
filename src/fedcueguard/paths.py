import os
from datetime import datetime
from pathlib import Path

from fedcueguard.config import study_config
from fedcueguard.types import (
    Architecture,
    ArtifactName,
    CachedStage,
    DataIntegrityError,
    DirectoryName,
    EdgeModel,
    EvidenceFile,
    ExternalDataset,
    ExternalDirectory,
    ExternalGlob,
    ExternalSubdir,
    FileDigest,
    FileName,
    FitTable,
    LogFileFormat,
    PaperFile,
    PaperSQL,
    ParquetInput,
    PreparedTable,
    PublicationArea,
    ReleaseFormat,
    ReservedPrefix,
    Rotation,
    SciencePackage,
    SourcePattern,
    StudyFigure,
    StudyTable,
)


def screen_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.SCREEN_REPORT


def teaching_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.TEACHING_REPORT


def evaluation_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.EVALUATION_REPORT


def exchange_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.EXCHANGE_REPORT


def residual_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.RESIDUAL_REPORT


def compact_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.COMPACT_REPORT


def release_directory(
    rotation: Rotation, profile: ReleaseFormat = ReleaseFormat.GUARDED_RESIDUAL
) -> Path:
    name = SourcePattern.RELEASE.format(seed=rotation.seed, recipient=rotation.recipient)
    if profile is not ReleaseFormat.CYCLIC:
        name = SourcePattern.PROFILE_RELEASE.format(name=name, profile=profile)
    return Path(DirectoryName.OUTPUTS) / DirectoryName.RELEASES / name


def feedback_path(rotation: Rotation, profile: ReleaseFormat = ReleaseFormat.CYCLIC) -> Path:
    name = SourcePattern.CACHED.format(key=release_directory(rotation, profile).name)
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
    return Path(DirectoryName.OUTPUTS) / DirectoryName.TABLES / name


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


def edge_directory() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.EDGE


def edge_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.EDGE_REPORT


def edge_windows_path(tag: FileName) -> Path:
    return edge_directory() / SourcePattern.EDGE_WINDOWS.format(tag=tag)


def edge_model_path(model: EdgeModel, tag: FileName) -> Path:
    return edge_directory() / SourcePattern.EDGE_MODEL.format(model=model, tag=tag)


def edge_reference_path(model: EdgeModel, tag: FileName) -> Path:
    return edge_directory() / SourcePattern.EDGE_REFERENCE.format(model=model, tag=tag)


def edge_meta_path(tag: FileName) -> Path:
    return edge_directory() / SourcePattern.EDGE_META.format(tag=tag)


def profiles_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.PROFILES_REPORT


def generalization_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.GENERALIZATION_REPORT


def perturbation_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.PERTURBATION_REPORT


def drift_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.DRIFT_REPORT


def calibration_curve_report_path() -> Path:
    return (
        Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.CALIBRATION_CURVE_REPORT
    )


def external_report_path(dataset: ExternalDataset) -> Path:
    return (
        Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / dataset / ArtifactName.EXTERNAL_REPORT
    )


def replicate_report_path(name: FileName) -> Path:
    return (
        Path(DirectoryName.OUTPUTS) / DirectoryName.REPLICATE / name / ArtifactName.REPLICATE_REPORT
    )


def shared_dataset_directory(dataset: ExternalDataset) -> Path:
    names = {
        ExternalDataset.TON_IOT: ExternalDirectory.TON_IOT,
        ExternalDataset.CIC_IOT_2023: ExternalDirectory.CIC_IOT_2023,
        ExternalDataset.CICIOMT_2024: ExternalDirectory.CICIOMT_2024,
        ExternalDataset.N_BAIOT: ExternalDirectory.N_BAIOT,
        ExternalDataset.GOTHAM_2025: ExternalDirectory.GOTHAM_2025,
        ExternalDataset.EDGE_IIOTSET: ExternalDirectory.EDGE_IIOTSET,
        ExternalDataset.HITL: ExternalDirectory.HITL,
        ExternalDataset.CIC_IOT_DIAD_2024: ExternalDirectory.CIC_IOT_DIAD_2024,
    }
    return Path(DirectoryName.DATA) / DirectoryName.SHARED / names[dataset]


def external_cache_path(dataset: ExternalDataset) -> Path:
    name = SourcePattern.CACHE_NPZ.format(key=dataset)
    return Path(DirectoryName.OUTPUTS) / DirectoryName.CACHE / name


def cohort_digests_path(directory: Path) -> Path:
    return directory / ArtifactName.COHORT_DIGESTS


def cache_digests_path(path: Path) -> Path:
    return path.with_suffix(ArtifactName.CACHE_DIGESTS)


def cohort_archive_paths(directory: Path) -> tuple[Path, Path]:
    return (directory / ArtifactName.PROGRAMS_ARCHIVE, directory / ArtifactName.WINDOWS_ARCHIVE)


def ton_iot_csv_files() -> tuple[tuple[Path, ...], tuple[Path, ...]]:
    root = shared_dataset_directory(ExternalDataset.TON_IOT) / ExternalSubdir.TON_PROCESSED
    linux = tuple(sorted((root / ExternalSubdir.TON_LINUX).glob(ExternalGlob.TON_LINUX)))
    network = tuple(sorted((root / ExternalSubdir.TON_NETWORK).glob(ExternalGlob.TON_NETWORK)))
    return linux, network


def ciciot_csv_files() -> tuple[Path, ...]:
    root = (
        shared_dataset_directory(ExternalDataset.CIC_IOT_2023)
        / ExternalSubdir.CICIOT_CSV
        / ExternalSubdir.CICIOT_MERGED
    )
    return tuple(sorted(root.glob(ExternalGlob.CICIOT_MERGED)))


def ciciomt_csv_files(split: ExternalSubdir) -> tuple[Path, ...]:
    root = (
        shared_dataset_directory(ExternalDataset.CICIOMT_2024)
        / ExternalSubdir.CICIOMT_WIFI
        / ExternalSubdir.CICIOMT_ATTACKS
        / ExternalSubdir.CICIOMT_CSV
        / split
    )
    return tuple(sorted(root.glob(ExternalGlob.CSV)))


def nbaiot_devices() -> tuple[Path, ...]:
    root = shared_dataset_directory(ExternalDataset.N_BAIOT)
    return tuple(
        sorted(
            path for path in root.iterdir() if (path / ExternalSubdir.NBAIOT_BENIGN_FILE).is_file()
        )
    )


def nbaiot_csv_files() -> tuple[Path, ...]:
    return tuple(
        path for device in nbaiot_devices() for path in sorted(device.rglob(ExternalGlob.CSV))
    )


def gotham_csv_files() -> tuple[Path, ...]:
    root = (
        shared_dataset_directory(ExternalDataset.GOTHAM_2025)
        / ExternalSubdir.GOTHAM_EXTRACTED
        / ExternalSubdir.GOTHAM_PROCESSED
    )
    return tuple(sorted(root.glob(ExternalGlob.GOTHAM_CSV)))


def edge_iiot_csv_files() -> tuple[tuple[Path, ...], tuple[Path, ...]]:
    root = shared_dataset_directory(ExternalDataset.EDGE_IIOTSET) / ExternalSubdir.EDGE_INNER
    normal = tuple(sorted((root / ExternalSubdir.EDGE_NORMAL).glob(f"*/{ExternalGlob.CSV}")))
    attack = tuple(sorted((root / ExternalSubdir.EDGE_ATTACK).glob(ExternalGlob.CSV)))
    return normal, attack


def hitl_csv_file() -> Path:
    return shared_dataset_directory(ExternalDataset.HITL) / ExternalSubdir.HITL_FILE


def diad_csv_files() -> tuple[Path, ...]:
    root = shared_dataset_directory(ExternalDataset.CIC_IOT_DIAD_2024) / ExternalSubdir.DIAD_FLOW
    return tuple(sorted(root.rglob(ExternalGlob.CSV)))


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


def parquet_file(lab: Architecture, name: ParquetInput) -> Path:
    root = development_file(FileName(lab))
    matches = list(root.rglob(name))
    if len(matches) != 1:
        raise DataIntegrityError(f"Expected one {name} under {root}, found {len(matches)}")
    path = matches[0]
    if not path.resolve().is_relative_to(root.resolve()):
        raise DataIntegrityError(f"Parquet file outside architecture directory: {path}")
    return path


def program_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.PROGRAM_REPORT


def baseline_report_path() -> Path:
    return Path(DirectoryName.OUTPUTS) / DirectoryName.REPORTS / ArtifactName.BASELINE_REPORT


def publication_file(name: PaperFile) -> Path:
    return Path(DirectoryName.CONFIGS) / DirectoryName.PUBLICATION / name


def publication_sql(name: PaperSQL) -> Path:
    return package_root() / DirectoryName.PAPER_SQL / name


def sql_source_name(name: PaperSQL) -> FileName:
    source = Path(DirectoryName.SOURCE) / package_root().name / DirectoryName.PAPER_SQL / name
    return FileName(source.as_posix())


def published_root() -> Path:
    return Path(DirectoryName.RESULTS)


def publication_path(
    root: Path, kind: DirectoryName, area: PublicationArea, name: FileName
) -> Path:
    if not name.isidentifier():
        raise DataIntegrityError(f"Invalid publication name {name}")
    return root / kind / area / name


def reserved_copy(folder: Path) -> Path:
    return folder / "backup"


def evidence_file(root: Path, name: EvidenceFile) -> Path:
    return root / DirectoryName.EVIDENCE / name


def performance_file(root: Path, name: FitTable) -> Path:
    return root / DirectoryName.TABLES / PublicationArea.PERFORMANCE / name


def study_figure(root: Path, name: StudyFigure) -> Path:
    return root / DirectoryName.FIGURES / DirectoryName.STUDY / name


def study_table(root: Path, name: StudyTable) -> Path:
    return root / DirectoryName.TABLES / DirectoryName.STUDY / name
