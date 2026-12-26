from fedcueguard.types import FrozenRecord, ItemCount, Share


class CalibrationPointRow(FrozenRecord):
    eligible_rotations: ItemCount
    sample_count: ItemCount
    effective_rate: Share
    marginal_false_alerts: Share | None
    tail_false_alerts: Share | None
    marginal_coverage: Share | None
    tail_coverage: Share | None


class CalibrationCurveReport(FrozenRecord):
    draws: ItemCount
    alert_rate: Share
    rows: tuple[CalibrationPointRow, ...]
