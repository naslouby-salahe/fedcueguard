from fedcueguard.types import (
    CueMode,
    ExternalDataset,
    ExternalModelName,
    FrozenRecord,
    ItemCount,
    Share,
)


class ExternalModelRow(FrozenRecord):
    dataset: ExternalDataset
    cue: CueMode
    model: ExternalModelName
    matched_coverage: Share
    roc_auc: Share
    marginal_false_alerts: Share
    tail_false_alerts: Share
    tail_coverage: Share
    tail_any_hit: Share


class ExternalReport(FrozenRecord):
    dataset: ExternalDataset
    site_count: ItemCount
    rows: tuple[ExternalModelRow, ...]
