from fedcueguard.types import (
    CalibrationPolicy,
    DedupMode,
    FrozenRecord,
    ItemCount,
    Measurement,
    Percent,
    Share,
)


class DedupRow(FrozenRecord):
    mode: DedupMode
    calibration_runs: ItemCount
    tail_false_alerts: Share
    marginal_false_alerts: Share
    tail_coverage: Share


class DriftPolicyRow(FrozenRecord):
    policy: CalibrationPolicy
    parameter: Measurement
    false_alerts: Percent
    coverage: Percent
    any_hit: Percent


class DriftReport(FrozenRecord):
    rotations: ItemCount
    dedup_rows: tuple[DedupRow, ...]
    policy_rows: tuple[DriftPolicyRow, ...]
