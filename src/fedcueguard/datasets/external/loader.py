from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.lib.npyio import NpzFile

from fedcueguard.config import study_config
from fedcueguard.datasets.external.ciciomt import build_ciciomt
from fedcueguard.datasets.external.ciciot import build_ciciot
from fedcueguard.datasets.external.cohorts.diad import build_diad
from fedcueguard.datasets.external.cohorts.edge_iiot import build_edge_iiot
from fedcueguard.datasets.external.cohorts.gotham import build_gotham
from fedcueguard.datasets.external.cohorts.hitl import build_hitl
from fedcueguard.datasets.external.cohorts.nbaiot import build_nbaiot
from fedcueguard.datasets.external.ton_iot import build_ton_iot
from fedcueguard.paths import (
    cache_digests_path,
    ciciomt_csv_files,
    ciciot_csv_files,
    diad_csv_files,
    edge_iiot_csv_files,
    external_cache_path,
    gotham_csv_files,
    hitl_csv_file,
    nbaiot_csv_files,
    source_files,
    ton_iot_csv_files,
)
from fedcueguard.runtime.logs import step
from fedcueguard.runtime.reuse import fingerprint, sources_fingerprint
from fedcueguard.runtime.storage import file_digest, read_record, write_record
from fedcueguard.types import (
    ColumnName,
    DataIntegrityError,
    ExternalCacheKey,
    ExternalCohort,
    ExternalDataset,
    ExternalSite,
    ExternalSubdir,
    FileDigest,
    FileName,
    FloatMatrix,
    FrozenRecord,
    IntVector,
    Panels,
    SciencePackage,
    Switch,
    TrafficBucket,
)


@dataclass(frozen=True, slots=True)
class _CachedArrays:
    site_episodes: IntVector
    buckets: tuple[TrafficBucket, ...]
    lengths: IntVector
    windows: FloatMatrix
    hosts: FloatMatrix


def _save_cache(cache: Path, cohort: ExternalCohort) -> None:
    cache.parent.mkdir(parents=True, exist_ok=True)
    hosts_list = [site.hosts for site in cohort.sites if site.hosts is not None]
    hosts = np.vstack(hosts_list) if hosts_list else np.empty((0, 0), dtype=np.float64)
    cal_win = (
        cohort.calibration.windows
        if cohort.calibration is not None
        else np.empty((0, 0), dtype=np.float64)
    )
    cal_len = (
        cohort.calibration.lengths
        if cohort.calibration is not None
        else np.empty(0, dtype=np.int64)
    )
    np.savez_compressed(
        cache,
        columns=np.array(cohort.columns),
        site_episodes=np.array([len(site.buckets) for site in cohort.sites], dtype=np.int64),
        buckets=np.array([ColumnName(bucket) for site in cohort.sites for bucket in site.buckets]),
        lengths=np.concatenate([site.panels.lengths for site in cohort.sites]),
        windows=np.vstack([site.panels.windows for site in cohort.sites]),
        hosts=hosts,
        cal_windows=cal_win,
        cal_lengths=cal_len,
    )


def _split_sites(cached: _CachedArrays) -> tuple[ExternalSite, ...]:
    ep_offset = 0
    win_offset = 0
    sites: list[ExternalSite] = []
    for count_raw in cached.site_episodes.flat:
        count = count_raw.item()
        ep_end = ep_offset + count
        lengths = cached.lengths[ep_offset:ep_end]
        win_count = lengths.sum(dtype=np.int64).item()
        win_end = win_offset + win_count
        site_hosts = cached.hosts[ep_offset:ep_end] if cached.hosts.size else None
        sites.append(
            ExternalSite(
                Panels(cached.windows[win_offset:win_end], lengths),
                cached.buckets[ep_offset:ep_end],
                site_hosts,
            )
        )
        ep_offset = ep_end
        win_offset = win_end
    return tuple(sites)


def _load_cache(cache: Path, dataset: ExternalDataset) -> ExternalCohort:
    with cache.open("rb") as handle, NpzFile(handle, allow_pickle=False) as stored:
        columns = tuple(
            ColumnName(item.item())
            for item in np.asarray(stored[ExternalCacheKey.COLUMNS], dtype=np.str_).flat
        )
        raw_buckets = tuple(
            TrafficBucket(item.item())
            for item in np.asarray(stored[ExternalCacheKey.BUCKETS], dtype=np.str_).flat
        )
        cached = _CachedArrays(
            site_episodes=np.asarray(stored[ExternalCacheKey.SITE_EPISODES], dtype=np.int64),
            buckets=raw_buckets,
            lengths=np.asarray(stored[ExternalCacheKey.LENGTHS], dtype=np.int64),
            windows=np.asarray(stored[ExternalCacheKey.WINDOWS], dtype=np.float64),
            hosts=np.asarray(stored[ExternalCacheKey.HOSTS], dtype=np.float64),
        )
        cal_len = np.asarray(stored[ExternalCacheKey.CAL_LENGTHS], dtype=np.int64)
        cal_win = np.asarray(stored[ExternalCacheKey.CAL_WINDOWS], dtype=np.float64)
    calibration = Panels(cal_win, cal_len) if cal_len.size else None
    return ExternalCohort(dataset, columns, _split_sites(cached), calibration)


class _Provenance(FrozenRecord):
    source: FileDigest
    settings: FileDigest
    archive: FileDigest


def _benchmark_inputs(dataset: ExternalDataset) -> tuple[Path, ...]:
    match dataset:
        case ExternalDataset.TON_IOT:
            linux, net = ton_iot_csv_files()
            return (*linux, *net)
        case ExternalDataset.CIC_IOT_2023:
            return ciciot_csv_files()
        case ExternalDataset.CICIOMT_2024:
            return (
                *ciciomt_csv_files(ExternalSubdir.TRAIN),
                *ciciomt_csv_files(ExternalSubdir.TEST),
            )
        case _:
            raise DataIntegrityError(f"Unsupported external dataset: {dataset}")


def _cohort_inputs(dataset: ExternalDataset) -> tuple[Path, ...]:
    match dataset:
        case ExternalDataset.N_BAIOT:
            return nbaiot_csv_files()
        case ExternalDataset.GOTHAM_2025:
            return gotham_csv_files()
        case ExternalDataset.EDGE_IIOTSET:
            return tuple(path for group in edge_iiot_csv_files() for path in group)
        case ExternalDataset.CIC_IOT_DIAD_2024:
            return diad_csv_files()
        case ExternalDataset.HITL:
            return (hitl_csv_file(),)
        case _:
            return _benchmark_inputs(dataset)


def _sources(dataset: ExternalDataset) -> FileDigest:
    inputs = _cohort_inputs(dataset)
    files = source_files(SciencePackage.DATASETS)
    files.update({FileName(f"{idx}:{path.name}"): path for idx, path in enumerate(inputs)})
    return sources_fingerprint(files)


def _matches(cache: Path, source: FileDigest, settings: FileDigest) -> Switch:
    marker = cache_digests_path(cache)
    if not cache.is_file() or not marker.is_file():
        return Switch(0)
    saved = read_record(marker, _Provenance)
    return Switch(
        saved == _Provenance(source=source, settings=settings, archive=file_digest(cache))
    )


@step
def load_external_dataset(dataset: ExternalDataset) -> ExternalCohort:
    cache = external_cache_path(dataset)
    source = _sources(dataset)
    settings = fingerprint(study_config())
    if _matches(cache, source, settings):
        return _load_cache(cache, dataset)
    match dataset:
        case ExternalDataset.TON_IOT:
            cohort = build_ton_iot()
        case ExternalDataset.CIC_IOT_2023:
            cohort = build_ciciot()
        case ExternalDataset.CICIOMT_2024:
            cohort = build_ciciomt()
        case ExternalDataset.N_BAIOT:
            cohort = build_nbaiot()
        case ExternalDataset.GOTHAM_2025:
            cohort = build_gotham()
        case ExternalDataset.EDGE_IIOTSET:
            cohort = build_edge_iiot()
        case ExternalDataset.CIC_IOT_DIAD_2024:
            cohort = build_diad()
        case ExternalDataset.HITL:
            cohort = build_hitl()
    _save_cache(cache, cohort)
    write_record(
        cache_digests_path(cache),
        _Provenance(source=source, settings=settings, archive=file_digest(cache)),
    )
    return cohort
