from fedcueguard.types import (
    FrozenRecord,
    ItemCount,
    NoiseScale,
    PrivacyDelta,
    PrivacyEpsilon,
    Share,
    Switch,
)


class PerturbationRow(FrozenRecord):
    strict_fits: ItemCount
    supported_fits: ItemCount
    epsilon: PrivacyEpsilon
    denoise: Switch
    moment_sigma: NoiseScale | None
    upload_sigma: NoiseScale | None
    matched_coverage: Share | None
    tail_coverage: Share | None
    false_alerts: Share | None


class PerturbationReport(FrozenRecord):
    rotations: ItemCount
    delta: PrivacyDelta
    rows: tuple[PerturbationRow, ...]
