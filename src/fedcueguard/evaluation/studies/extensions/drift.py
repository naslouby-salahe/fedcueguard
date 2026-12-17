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
    strict_fits: ItemCount
    mode: DedupMode
    calibration_runs: ItemCount
    tail_false_alerts: Share | None
    marginal_false_alerts: Share | None
    tail_coverage: Share | None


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
