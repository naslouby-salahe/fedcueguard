from fedcueguard.types import (
    ByteCount,
    FileName,
    FrozenRecord,
    ItemCount,
    ReplicateMode,
    Share,
    VariantLabel,
)


class ReplicateRow(FrozenRecord):
    variant: VariantLabel
    supported_fits: ItemCount
    matched_coverage: Share
    tail_coverage: Share
    false_alerts: Share
    detector_bytes: ByteCount
    upload_bytes: ByteCount


class ReplicateReport(FrozenRecord):
    mode: ReplicateMode
    target: FileName
    rotations: ItemCount
    rows: tuple[ReplicateRow, ...]
