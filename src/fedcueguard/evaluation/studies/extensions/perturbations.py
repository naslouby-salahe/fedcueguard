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
    epsilon: PrivacyEpsilon
    denoise: Switch
    moment_sigma: NoiseScale
    upload_sigma: NoiseScale
    matched_coverage: Share
    tail_coverage: Share
    false_alerts: Share


class PerturbationReport(FrozenRecord):
    rotations: ItemCount
    delta: PrivacyDelta
    rows: tuple[PerturbationRow, ...]
