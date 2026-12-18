from collections.abc import Sequence
from pathlib import Path

from fedcueguard.datasets.external.cohorts.chronological import chronological_cohort, read_head
from fedcueguard.paths import diad_csv_files
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ColumnIndex,
    ColumnName,
    DataIntegrityError,
    DiadAttack,
    DiadTextColumn,
    ExternalCohort,
    ExternalDataset,
    FileName,
    ItemCount,
    TrafficBucket,
)


def bucket_for_stem(stem: FileName) -> TrafficBucket:
    ordered = (
        (DiadAttack.BENIGN, TrafficBucket.BENIGN),
        (DiadAttack.MIRAI, TrafficBucket.MIRAI),
        (DiadAttack.SYN, TrafficBucket.SYN_DOS),
        (DiadAttack.UDP, TrafficBucket.UDP_DOS),
        (DiadAttack.DOS_TCP, TrafficBucket.TCP_DOS),
        (DiadAttack.DOS_HTTP, TrafficBucket.TCP_DOS),
        (DiadAttack.DDOS_HTTP, TrafficBucket.TCP_DOS),
        (DiadAttack.ACK_FRAGMENTATION, TrafficBucket.TCP_DOS),
        (DiadAttack.ICMP_FLOOD, TrafficBucket.ICMP_DOS),
        (DiadAttack.ICMP_FRAGMENTATION, TrafficBucket.ICMP_DOS),
        (DiadAttack.ARP_SPOOFING, TrafficBucket.ARP),
        (DiadAttack.VULNERABILITY_SCAN, TrafficBucket.RECON),
    )
    for prefix, bucket in ordered:
        if stem.startswith(prefix):
            return bucket
    return TrafficBucket.OTHER_ATTACK


def _numeric_positions(header: Sequence[ColumnName]) -> list[ColumnIndex]:
    skipped = {ColumnName(name) for name in DiadTextColumn}
    return [ColumnIndex(pos) for pos, name in enumerate(header) if name not in skipped]


def _has_header(path: Path) -> bool:
    header, _ = read_head(path, ItemCount(0))
    return header[:1] == [DiadTextColumn.FLOW_ID]


@step
def build_diad() -> ExternalCohort:
    files = tuple(path for path in diad_csv_files() if _has_header(path))
    if not files:
        raise DataIntegrityError("No CIC-IoT-DIAD-2024 flow files with a header were found")
    buckets = [bucket_for_stem(FileName(path.name)) for path in files]
    sites, columns = chronological_cohort(
        ExternalDataset.CIC_IOT_DIAD_2024, files, buckets, _numeric_positions
    )
    return ExternalCohort(ExternalDataset.CIC_IOT_DIAD_2024, columns, sites, None)
