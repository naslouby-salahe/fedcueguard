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
    calibration_runs: tuple[ItemCount, ...]
    novel_matched: Share | None
    novel_strict: Share | None
    marginal_coverage: Share | None
    marginal_false_alerts: Share | None
    tail_false_alerts: Share | None
    tail_coverage: Share | None
    tail_any_hit: Share | None
    stream_false_alerts: Share | None
    stream_coverage: Share | None


class ExternalSplit(FrozenRecord):
    recipient: ItemCount
    calibration: ItemCount
    test_benign: ItemCount
    test_positive: ItemCount
    repeated_positive: ItemCount
    rows: tuple[ExternalModelRow, ...]
    accepted: tuple[ItemCount, ...]
    donor_bytes: tuple[ItemCount, ...]


class ExternalReport(FrozenRecord):
    dataset: ExternalDataset
    site_count: ItemCount
    splits: tuple[ExternalSplit, ...]
    rows: tuple[ExternalModelRow, ...]


@dataclass(frozen=True, slots=True)
class ModelOutcome:
    metrics: FitMetrics
    novel: FitMetrics
    calibration_runs: ItemCount
    stream_false_alerts: Share
    stream_coverage: Share


@dataclass(frozen=True, slots=True)
class ExternalKey:
    supervision: Supervision
    cue: CueMode
    model: ExternalModelName


def _present(values: list[Share | None]) -> ItemCount:
    return ItemCount(len(values) - values.count(None))


def _stream_means(items: list[ModelOutcome]) -> tuple[Share | None, Share | None]:
    return (
        available_mean([item.stream_false_alerts for item in items]),
        available_mean([item.stream_coverage for item in items]),
    )


def _extra_means(items: list[ModelOutcome]) -> tuple[Share | None, Share | None, Share | None]:
    return (
        available_mean([i.novel[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE] for i in items]),
        available_mean([i.novel[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE] for i in items]),
        available_mean([i.metrics[OperatingPoint.MARGINAL][Metric.COVERAGE] for i in items]),
    )


def _row(dataset: ExternalDataset, key: ExternalKey, items: list[ModelOutcome]) -> ExternalModelRow:
    rank = [item.metrics[OperatingPoint.RANKING] for item in items]
    tail = [item.metrics[OperatingPoint.POPULATION_TAIL] for item in items]
    matched = [r[Metric.MATCHED_COVERAGE] for r in rank]
    coverage = [r[Metric.COVERAGE] for r in tail]
    marginal = [item.metrics[OperatingPoint.MARGINAL][Metric.FALSE_ALERTS] for item in items]
    stream_false, stream_cover = _stream_means(items)
    filtered, strict, marginal_cover = _extra_means(items)
    return ExternalModelRow(
        dataset=dataset,
        cue=key.cue,
        model=key.model,
        supervision=key.supervision,
        matched_sites=_present(matched),
        tail_sites=_present(coverage),
        matched_coverage=available_mean(matched),
        roc_auc=available_mean([r[Metric.ROC_AUC] for r in rank]),
        calibration_runs=tuple(i.calibration_runs for i in items),
        novel_matched=filtered,
        novel_strict=strict,
        marginal_coverage=marginal_cover,
        marginal_false_alerts=available_mean(marginal),
        tail_false_alerts=available_mean([r[Metric.FALSE_ALERTS] for r in tail]),
        tail_coverage=available_mean(coverage),
        tail_any_hit=available_mean([r[Metric.ANY_HIT] for r in tail]),
        stream_false_alerts=stream_false,
        stream_coverage=stream_cover,
    )


def aggregate_rows(
    dataset: ExternalDataset, store: dict[ExternalKey, list[ModelOutcome]]
) -> tuple[ExternalModelRow, ...]:
    return tuple(_row(dataset, key, items) for key, items in store.items())
