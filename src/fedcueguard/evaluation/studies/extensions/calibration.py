from fedcueguard.types import FrozenRecord, ItemCount, Share


class CalibrationPointRow(FrozenRecord):
    sample_count: ItemCount
    effective_rate: Share
    marginal_false_alerts: Share
    tail_false_alerts: Share
    marginal_coverage: Share
    tail_coverage: Share


class CalibrationCurveReport(FrozenRecord):
    draws: ItemCount
    alert_rate: Share
    rows: tuple[CalibrationPointRow, ...]
