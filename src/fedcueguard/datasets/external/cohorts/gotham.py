import csv
import re
from collections.abc import Sequence
from pathlib import Path

from fedcueguard.config import study_config
from fedcueguard.datasets.external.cohorts.episodes import (
    Collector,
    accepts,
    add_row,
    is_full,
    merge_collectors,
    new_collector,
    parse_token,
    require_attacks,
    shared_caps,
)
from fedcueguard.paths import gotham_csv_files
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ColumnIndex,
    ColumnName,
    CsvToken,
    DataIntegrityError,
    ExternalCohort,
    ExternalDataset,
    ExternalSite,
    FileName,
    GothamFeature,
    GothamLabel,
    ItemCount,
    TextEncoding,
    TrafficBucket,
)

_FAMILY = re.compile(r"^iotsim-(?P<family>.+?)-\d+$")


def _buckets() -> tuple[TrafficBucket, ...]:
    return (
        TrafficBucket.BENIGN,
        TrafficBucket.MIRAI,
        TrafficBucket.UDP_DOS,
        TrafficBucket.TCP_DOS,
        TrafficBucket.ICMP_DOS,
        TrafficBucket.RECON,
        TrafficBucket.OTHER_ATTACK,
    )


def _bucket_for(label: CsvToken) -> TrafficBucket | None:
    text = label.strip()
    if text == GothamLabel.BENIGN:
        return TrafficBucket.BENIGN
    if text == GothamLabel.UNKNOWN:
        return None
    ordered = (
        (GothamLabel.SCAN, TrafficBucket.RECON),
        (GothamLabel.UDP_FLOOD, TrafficBucket.UDP_DOS),
        (GothamLabel.ICMP_FLOOD, TrafficBucket.ICMP_DOS),
        (GothamLabel.TCP_FLOOD, TrafficBucket.TCP_DOS),
    )
    for token, bucket in ordered:
        if token in text:
            return bucket
    return TrafficBucket.MIRAI if text.startswith(GothamLabel.MIRAI) else TrafficBucket.OTHER_ATTACK


def _family(path: Path) -> FileName:
    found = _FAMILY.match(path.stem)
    if found is None:
        raise DataIntegrityError(f"Unexpected Gotham2025 file name: {path.name}")
    return FileName(found.group("family"))


def _site_files(files: tuple[Path, ...]) -> list[list[Path]]:
    families = sorted({_family(path) for path in files})
    sites: list[list[Path]] = [[] for _ in range(study_config().external.site_count)]
    for path in files:
        sites[families.index(_family(path)) % len(sites)].append(path)
    return sites


def _row_bucket(raw: Sequence[CsvToken], width: ItemCount) -> TrafficBucket | None:
    return _bucket_for(raw[-1]) if len(raw) == width else None


def _consume(
    state: Collector, raw: Sequence[CsvToken], positions: Sequence[ColumnIndex], width: ItemCount
) -> None:
    bucket = _row_bucket(raw, width)
    if bucket is not None and accepts(state, bucket):
        add_row(state, bucket, [parse_token(raw[pos]) for pos in positions])


def _read_file(path: Path, state: Collector) -> None:
    wanted = [ColumnName(name) for name in GothamFeature]
    with path.open(encoding=TextEncoding.UTF8) as handle:
        reader = csv.reader(handle)
        header = [ColumnName(item) for item in next(reader, list[str]())]
        positions = [ColumnIndex(header.index(name)) for name in wanted]
        for cells in reader:
            if is_full(state):
                break
            _consume(state, [CsvToken(cell) for cell in cells], positions, ItemCount(len(header)))


@step
def build_gotham() -> ExternalCohort:
    sites: list[ExternalSite] = []
    for members in _site_files(gotham_csv_files()):
        if not members:
            raise DataIntegrityError("A Gotham2025 site has no files")
        caps = shared_caps(_buckets(), ItemCount(len(members)), ItemCount(1))
        states = [new_collector(caps) for _ in members]
        for path, state in zip(members, states, strict=True):
            _read_file(path, state)
        sites.append(merge_collectors(states, ExternalDataset.GOTHAM_2025))
    require_attacks(sites, ExternalDataset.GOTHAM_2025)
    columns = tuple(ColumnName(name) for name in GothamFeature)
    return ExternalCohort(ExternalDataset.GOTHAM_2025, columns, tuple(sites), None)
