from dataclasses import dataclass

from fedcueguard.evaluation.metrics import available_mean
from fedcueguard.types import (
    CueMode,
    ExternalDataset,
    ExternalModelName,
    FitMetrics,
    FrozenRecord,
    ItemCount,
    Metric,
    OperatingPoint,
    Share,
    Supervision,
)


class ExternalModelRow(FrozenRecord):
    dataset: ExternalDataset
    cue: CueMode
    model: ExternalModelName
    supervision: Supervision
    matched_sites: ItemCount
    tail_sites: ItemCount
    matched_coverage: Share | None
    roc_auc: Share | None
    marginal_false_alerts: Share | None
    tail_false_alerts: Share | None
    tail_coverage: Share | None
    tail_any_hit: Share | None


class ExternalSplit(FrozenRecord):
    recipient: ItemCount
    calibration: ItemCount
    test_benign: ItemCount
    test_positive: ItemCount
    rows: tuple[ExternalModelRow, ...]
    accepted: tuple[ItemCount, ...]
    donor_bytes: tuple[ItemCount, ...]


class ExternalReport(FrozenRecord):
    dataset: ExternalDataset
    site_count: ItemCount
    splits: tuple[ExternalSplit, ...]
    rows: tuple[ExternalModelRow, ...]


@dataclass(frozen=True, slots=True)
class ExternalKey:
    supervision: Supervision
    cue: CueMode
    model: ExternalModelName


def aggregate_rows(
    dataset: ExternalDataset, store: dict[ExternalKey, list[FitMetrics]]
) -> tuple[ExternalModelRow, ...]:
    rows: list[ExternalModelRow] = []
    for key, items in store.items():
        rank = [item[OperatingPoint.RANKING] for item in items]
        tail = [item[OperatingPoint.POPULATION_TAIL] for item in items]
        matched = [r[Metric.MATCHED_COVERAGE] for r in rank]
        coverage = [r[Metric.COVERAGE] for r in tail]
        rows.append(
            ExternalModelRow(
                dataset=dataset,
                cue=key.cue,
                model=key.model,
                supervision=key.supervision,
                matched_sites=ItemCount(len(matched) - matched.count(None)),
                tail_sites=ItemCount(len(coverage) - coverage.count(None)),
                matched_coverage=available_mean(matched),
                roc_auc=available_mean([r[Metric.ROC_AUC] for r in rank]),
                marginal_false_alerts=available_mean(
                    [m[OperatingPoint.MARGINAL][Metric.FALSE_ALERTS] for m in items]
                ),
                tail_false_alerts=available_mean([r[Metric.FALSE_ALERTS] for r in tail]),
                tail_coverage=available_mean(coverage),
                tail_any_hit=available_mean([r[Metric.ANY_HIT] for r in tail]),
            )
        )
    return tuple(rows)
