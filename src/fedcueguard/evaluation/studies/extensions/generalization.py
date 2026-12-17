from fedcueguard.types import (
    Architecture,
    CorruptionKind,
    DropoutRate,
    FamilyLabel,
    FoldIndex,
    FrozenRecord,
    ItemCount,
    Share,
    Switch,
)


class FamilyLeaveOutRow(FrozenRecord):
    family: FamilyLabel
    recipient: Architecture
    calibration_runs: ItemCount
    benign_runs: ItemCount
    positive_runs: ItemCount
    supported: Switch
    matched_coverage: Share | None
    tail_coverage: Share | None
    false_alerts: Share | None


class ClusterFoldRow(FrozenRecord):
    fold: FoldIndex
    recipient: Architecture
    calibration_runs: ItemCount
    benign_runs: ItemCount
    positive_runs: ItemCount
    supported: Switch
    matched_coverage: Share | None
    tail_coverage: Share | None
    false_alerts: Share | None


class FaultModeRow(FrozenRecord):
    kind: CorruptionKind
    rate: DropoutRate
    corrupted: ItemCount
    ungated_coverage: Share
    screened_coverage: Share
    fallback_rate: Share


class GeneralizationReport(FrozenRecord):
    lofo_rows: tuple[FamilyLeaveOutRow, ...]
    cluster_rows: tuple[ClusterFoldRow, ...]
    fault_rows: tuple[FaultModeRow, ...]
