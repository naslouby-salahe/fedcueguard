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
    evaluated_rotations: ItemCount
    layouts_evaluated: ItemCount
    strict_fits: ItemCount
    training_bytes: ByteCount | None
    matched_coverage: Share | None
    tail_coverage: Share | None
    false_alerts: Share | None
    detector_bytes: ByteCount | None
    upload_bytes: ByteCount | None


class ReplicateReport(FrozenRecord):
    mode: ReplicateMode
    target: FileName
    rotations: ItemCount
    rows: tuple[ReplicateRow, ...]
