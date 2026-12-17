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
    supported: Switch
    matched_coverage: Share
    tail_coverage: Share
    false_alerts: Share


class ClusterFoldRow(FrozenRecord):
    fold: FoldIndex
    recipient: Architecture
    supported: Switch
    matched_coverage: Share
    tail_coverage: Share
    false_alerts: Share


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
