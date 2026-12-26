from fedcueguard.types import (
    ByteCount,
    FileName,
    FrozenRecord,
    ItemCount,
    Repetition,
    ReplicateMode,
    Rotation,
    Share,
    VariantLabel,
)


class ReplicateFit(FrozenRecord):
    rotation: Rotation
    layout: Repetition
    matched: Share | None
    strict: Share | None
    false_alerts: Share | None
    detector_bytes: ByteCount
    upload_bytes: ByteCount
    donor_bytes: ByteCount
    mask_bytes: ByteCount
    discovery_up: ByteCount
    discovery_down: ByteCount
    boost_down: ByteCount
    training_bytes: ByteCount


class ReplicateRow(FrozenRecord):
    variant: VariantLabel
    fits: tuple[ReplicateFit, ...]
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
