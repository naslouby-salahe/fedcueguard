from collections.abc import Mapping, Sequence
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.evaluation.metrics import available_mean
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ByteCount,
    CoverageDifference,
    FloatVector,
    FrozenRecord,
    ItemCount,
    Metric,
    OperatingPoint,
    ProfileKind,
    Rotation,
    Share,
    Switch,
    VariantLabel,
)


class ProfileRow(FrozenRecord):
    kind: ProfileKind
    label: VariantLabel
    matched_coverage: Share
    strict_fits: ItemCount
    tail_coverage: Share | None
    false_alerts: Share | None
    roc_auc: Share
    detector_bytes: ByteCount
    upload_bytes: ByteCount
    supported_fits: ItemCount


class ProfileContrastRow(FrozenRecord):
    comparator: VariantLabel
    fits: ItemCount
    mean: CoverageDifference
    lower: CoverageDifference
    upper: CoverageDifference


class ProfileReport(FrozenRecord):
    rotations: ItemCount
    rows: tuple[ProfileRow, ...]
    contrasts: tuple[ProfileContrastRow, ...]


class ProfileObservation(FrozenRecord):
    rotation: Rotation
    supported: Switch
    kind: ProfileKind
    label: VariantLabel
    metrics: Mapping[OperatingPoint, Mapping[Metric, Share | None]]
    detector_bytes: ByteCount
    upload_bytes: ByteCount


def _metric_share(obs: ProfileObservation, point: OperatingPoint, metric: Metric) -> Share:
    found = obs.metrics[point][metric]
    if found is None:
        raise ValueError("Supported profile lacks a ranking metric")
    return found


def _mean_share(values: Sequence[Share]) -> Share:
    return Share(fmean(values)) if values else Share(0.0)


def _contrast_row(
    label: VariantLabel,
    baseline: Sequence[ProfileObservation],
    challenger: Sequence[ProfileObservation],
) -> ProfileContrastRow:
    rules = study_config().uncertainty
    diffs = np.array(
        [
            _metric_share(base, OperatingPoint.RANKING, Metric.MATCHED_COVERAGE)
            - _metric_share(other, OperatingPoint.RANKING, Metric.MATCHED_COVERAGE)
            for base, other in zip(baseline, challenger, strict=True)
        ],
        dtype=np.float64,
    )
    if not diffs.size:
        zero = CoverageDifference(0.0)
        return ProfileContrastRow(
            comparator=label, fits=ItemCount(0), mean=zero, lower=zero, upper=zero
        )
    rng = np.random.default_rng(study_config().calibration_curve.seed)
    indices = rng.integers(0, diffs.size, size=(rules.draws, diffs.size))
    boots: FloatVector = np.mean(diffs[indices], axis=1)
    bounds = np.quantile(boots, [rules.lower, rules.upper])
    return ProfileContrastRow(
        comparator=label,
        fits=ItemCount(diffs.size),
        mean=CoverageDifference(np.mean(diffs).item()),
        lower=CoverageDifference(bounds.take(0).item()),
        upper=CoverageDifference(bounds.take(1).item()),
    )


def _profile_row(label: VariantLabel, items: Sequence[ProfileObservation]) -> ProfileRow:
    matched = [
        _metric_share(item, OperatingPoint.RANKING, Metric.MATCHED_COVERAGE) for item in items
    ]
    tail = [item.metrics[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE] for item in items]
    alerts = [item.metrics[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS] for item in items]
    aucs = [_metric_share(item, OperatingPoint.RANKING, Metric.ROC_AUC) for item in items]
    return ProfileRow(
        kind=items[0].kind,
        label=label,
        matched_coverage=_mean_share(matched),
        strict_fits=ItemCount(len(tail) - tail.count(None)),
        tail_coverage=available_mean(tail),
        false_alerts=available_mean(alerts),
        roc_auc=_mean_share(aucs),
        detector_bytes=ByteCount(round(fmean(item.detector_bytes for item in items))),
        upload_bytes=ByteCount(round(fmean(item.upload_bytes for item in items))),
        supported_fits=ItemCount(len(items)),
    )


@step
def summarize_profiles(
    rotations: ItemCount,
    observations: Sequence[ProfileObservation],
    reference: VariantLabel,
) -> ProfileReport:
    supported = [obs for obs in observations if obs.supported]
    grouped: dict[VariantLabel, list[ProfileObservation]] = {}
    for obs in supported:
        grouped.setdefault(obs.label, []).append(obs)
    rows = tuple(_profile_row(label, items) for label, items in grouped.items())
    baseline = grouped.get(reference, [])
    contrasts = tuple(
        _contrast_row(label, baseline, items)
        for label, items in grouped.items()
        if label != reference and len(items) == len(baseline)
    )
    return ProfileReport(rotations=rotations, rows=rows, contrasts=contrasts)
