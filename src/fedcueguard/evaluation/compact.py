from collections.abc import Sequence
from statistics import fmean, median
from typing import Protocol

from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ByteCount,
    CompactVariant,
    FitMetrics,
    FrozenRecord,
    ItemCount,
    MeanBytes,
    Means,
    Metric,
    OperatingPoint,
    Rotation,
    Share,
    Switch,
)


class LayoutFit(FrozenRecord):
    metrics: FitMetrics
    detector_bytes: ByteCount
    upload_bytes: ByteCount
    donor_bytes: ByteCount
    mask_bytes: ByteCount


class AdaptiveLayoutFit(LayoutFit):
    discovery_up: ByteCount
    discovery_down: ByteCount
    boost_down: ByteCount


class VariantFit(FrozenRecord):
    variant: CompactVariant
    layouts: tuple[LayoutFit, ...]


class RotationCompact(FrozenRecord):
    rotation: Rotation
    supported: Switch
    donors_used: ItemCount
    fits: tuple[VariantFit, ...]


class DetectorSize(FrozenRecord):
    smallest: ByteCount
    median: ByteCount
    largest: ByteCount
    mean_upload: MeanBytes


class VariantSummary(FrozenRecord):
    variant: CompactVariant
    means: Means
    size: DetectorSize


class CompactReport(FrozenRecord):
    supported_fits: ItemCount
    variants: tuple[VariantSummary, ...]
    results: tuple[RotationCompact, ...]


def layout_means(layouts: Sequence[FitMetrics]) -> FitMetrics:
    means: dict[OperatingPoint, dict[Metric, Share | None]] = {}
    for point, metrics in layouts[0].items():
        means[point] = {}
        for metric in metrics:
            values = [fit[point][metric] for fit in layouts]
            kept = [value for value in values if value is not None]
            complete = len(kept) == len(values)
            means[point][metric] = Share(fmean(kept)) if complete else None
    return means


class Measured[Kind](Protocol):
    @property
    def variant(self) -> Kind: ...

    @property
    def fits(self) -> tuple[FitMetrics, ...]: ...


def variant_metrics[Kind](items: Sequence[Measured[Kind]], variant: Kind) -> FitMetrics:
    return layout_means(next(item for item in items if item.variant == variant).fits)


def fit_of(result: RotationCompact, variant: CompactVariant) -> VariantFit:
    return next(fit for fit in result.fits if fit.variant == variant)


def rotation_metrics(result: RotationCompact, variant: CompactVariant) -> FitMetrics:
    return layout_means([layout.metrics for layout in fit_of(result, variant).layouts])


def mean_metrics(rotations: Sequence[FitMetrics]) -> Means:
    return {
        point: {
            metric: Share(
                fmean(value for fit in rotations if (value := fit[point][metric]) is not None)
            )
            for metric in metrics
            if all(fit[point][metric] is not None for fit in rotations)
        }
        for point, metrics in rotations[0].items()
    }


def _means(results: Sequence[RotationCompact], variant: CompactVariant) -> Means:
    return mean_metrics([rotation_metrics(result, variant) for result in results])


def _size(results: Sequence[RotationCompact], variant: CompactVariant) -> DetectorSize:
    layouts = [layout for result in results for layout in fit_of(result, variant).layouts]
    sizes = sorted(layout.detector_bytes for layout in layouts)
    return DetectorSize(
        smallest=sizes[0],
        median=ByteCount(round(median(sizes))),
        largest=sizes[-1],
        mean_upload=MeanBytes(fmean(layout.upload_bytes for layout in layouts)),
    )


@step
def summarize_compact(results: tuple[RotationCompact, ...]) -> CompactReport:
    supported = [result for result in results if result.supported]
    variants = [fit.variant for fit in results[0].fits]
    return CompactReport(
        supported_fits=ItemCount(len(supported)),
        variants=tuple(
            VariantSummary(
                variant=variant, means=_means(supported, variant), size=_size(supported, variant)
            )
            for variant in variants
        ),
        results=results,
    )
