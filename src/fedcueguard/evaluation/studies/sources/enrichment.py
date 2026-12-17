from collections.abc import Mapping, Sequence
from statistics import fmean

from fedcueguard.evaluation.compact import layout_means, mean_metrics, variant_metrics
from fedcueguard.evaluation.studies.attribution import covered, paired_gain
from fedcueguard.evaluation.summary import PairedGain
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    CoverageDifference,
    EnrichmentArm,
    EnrichmentSeries,
    EnrichmentVariant,
    FitMetrics,
    FrozenRecord,
    ItemCount,
    Means,
    Rotation,
    Share,
    Switch,
)


class ProviderFits(FrozenRecord):
    lab: Architecture
    fits: tuple[FitMetrics, ...]
    errors: tuple[Share, ...]


class EnrichmentFits(FrozenRecord):
    variant: EnrichmentVariant
    providers: tuple[ProviderFits, ...]

    @property
    def fits(self) -> tuple[FitMetrics, ...]:
        return tuple(fit for provider in self.providers for fit in provider.fits)

    @property
    def errors(self) -> tuple[Share, ...]:
        return tuple(error for provider in self.providers for error in provider.errors)


class RotationEnrichment(FrozenRecord):
    rotation: Rotation
    supported: Switch
    results: tuple[EnrichmentFits, ...]


class EnrichmentSummary(FrozenRecord):
    variant: EnrichmentVariant
    means: Means
    group_error: Share


class EnrichmentContrast(FrozenRecord):
    series: EnrichmentSeries
    positives: ItemCount
    gain: PairedGain
    local_error: Share
    external_error: Share
    provider_gains: Mapping[Architecture, CoverageDifference]


class EnrichmentReport(FrozenRecord):
    supported_fits: ItemCount
    variants: tuple[EnrichmentSummary, ...]
    contrasts: tuple[EnrichmentContrast, ...]
    results: tuple[RotationEnrichment, ...]


def _found(item: RotationEnrichment, variant: EnrichmentVariant) -> EnrichmentFits:
    return next(fits for fits in item.results if fits.variant == variant)


def _summary(
    results: Sequence[RotationEnrichment], variant: EnrichmentVariant
) -> EnrichmentSummary:
    return EnrichmentSummary(
        variant=variant,
        means=mean_metrics([variant_metrics(item.results, variant) for item in results]),
        group_error=Share(fmean(fmean(_found(item, variant).errors) for item in results)),
    )


def _provider_gain(
    results: Sequence[RotationEnrichment], local: EnrichmentVariant, external: EnrichmentVariant
) -> Mapping[Architecture, CoverageDifference]:
    labs = sorted({provider.lab for item in results for provider in _found(item, local).providers})
    return {
        lab: CoverageDifference(
            fmean(
                covered(layout_means(after.fits)) - covered(layout_means(before.fits))
                for item in results
                for before, after in zip(
                    _found(item, local).providers, _found(item, external).providers, strict=True
                )
                if before.lab is lab
            )
        )
        for lab in labs
    }


def _contrast(
    results: Sequence[RotationEnrichment], series: EnrichmentSeries, positives: ItemCount
) -> EnrichmentContrast:
    local = EnrichmentVariant(series=series, positives=positives, arm=EnrichmentArm.LOCAL)
    external = EnrichmentVariant(series=series, positives=positives, arm=EnrichmentArm.EXTERNAL)
    return EnrichmentContrast(
        series=series,
        positives=positives,
        gain=paired_gain(
            {item.rotation: covered(variant_metrics(item.results, external)) for item in results},
            {item.rotation: covered(variant_metrics(item.results, local)) for item in results},
        ),
        local_error=Share(fmean(fmean(_found(item, local).errors) for item in results)),
        external_error=Share(fmean(fmean(_found(item, external).errors) for item in results)),
        provider_gains=_provider_gain(results, local, external),
    )


@step
def summarize_enrichment(results: tuple[RotationEnrichment, ...]) -> EnrichmentReport:
    supported = [item for item in results if item.supported]
    variants = [fits.variant for fits in supported[0].results]
    return EnrichmentReport(
        supported_fits=ItemCount(len(supported)),
        variants=tuple(_summary(supported, variant) for variant in variants),
        contrasts=tuple(
            _contrast(supported, variant.series, variant.positives)
            for variant in variants
            if variant.arm is EnrichmentArm.LOCAL
        ),
        results=results,
    )
