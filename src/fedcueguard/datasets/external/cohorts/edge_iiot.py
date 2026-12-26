from collections.abc import Sequence
from pathlib import Path

from fedcueguard.datasets.external.cohorts.chronological import chronological_cohort, read_head
from fedcueguard.paths import edge_iiot_csv_files
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ColumnIndex,
    ColumnName,
    CsvToken,
    DataIntegrityError,
    EdgeAttack,
    EdgeTextColumn,
    ExternalCohort,
    ExternalDataset,
    ItemCount,
    TrafficBucket,
)


def _bucket_for(label: CsvToken) -> TrafficBucket:
    ordered = (
        (EdgeAttack.NORMAL, TrafficBucket.BENIGN),
        (EdgeAttack.DDOS_UDP, TrafficBucket.UDP_DOS),
        (EdgeAttack.DDOS_ICMP, TrafficBucket.ICMP_DOS),
        (EdgeAttack.DDOS_TCP, TrafficBucket.SYN_DOS),
        (EdgeAttack.DDOS_HTTP, TrafficBucket.TCP_DOS),
        (EdgeAttack.PORT_SCANNING, TrafficBucket.RECON),
        (EdgeAttack.VULNERABILITY_SCANNER, TrafficBucket.RECON),
        (EdgeAttack.OS_FINGERPRINTING, TrafficBucket.RECON),
        (EdgeAttack.MITM, TrafficBucket.ARP),
    )
    for token, bucket in ordered:
        if label.strip() == token:
            return bucket
    return TrafficBucket.OTHER_ATTACK


def _numeric_positions(header: Sequence[ColumnName]) -> list[ColumnIndex]:
    skipped = {ColumnName(name) for name in EdgeTextColumn}
    return [ColumnIndex(pos) for pos, name in enumerate(header) if name not in skipped]


def _file_bucket(path: Path) -> TrafficBucket:
    header, rows = read_head(path, ItemCount(1))
    if not rows:
        raise DataIntegrityError(f"Edge-IIoTset file has no rows: {path}")
    return _bucket_for(rows[0][header.index(ColumnName(EdgeTextColumn.ATTACK_TYPE))])


@step
def build_edge_iiot() -> ExternalCohort:
    normal, attack = edge_iiot_csv_files()
    files = (*normal, *attack)
    buckets = [_file_bucket(path) for path in files]
    sites, columns = chronological_cohort(
        ExternalDataset.EDGE_IIOTSET, files, buckets, _numeric_positions
    )
    return ExternalCohort(ExternalDataset.EDGE_IIOTSET, columns, sites, None)
