from collections.abc import Mapping
from dataclasses import dataclass
from statistics import fmean, median

from fedcueguard.config import study_config
from fedcueguard.evaluation.compact import CompactReport, rotation_metrics
from fedcueguard.evaluation.studies.budget import BudgetReport
from fedcueguard.evaluation.summary import PairedGain
from fedcueguard.runtime.logs import emit, step
from fedcueguard.types import (
    Accounting,
    Architecture,
    BudgetVariant,
    CompactVariant,
    Contender,
    Contrast,
    CoverageDifference,
    DataIntegrityError,
    FrozenRecord,
    GroupRule,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    Metric,
    OperatingPoint,
    Rotation,
    Share,
    TeachingRule,
)


class AttributionReport(FrozenRecord):
    contrasts: Mapping[Contrast, PairedGain]
    recipients: Mapping[Architecture, Mapping[Contender, Share]]


@dataclass(frozen=True, slots=True)
class _Pairing:
    leader: Contender
    rival: Contender


def _pairing(contrast: Contrast) -> _Pairing:
    match contrast:
        case Contrast.COMPACT_VERSUS_SMALL_FOREST:
            pairing = _Pairing(Contender.COMPACT, Contender.SMALL_FOREST)
        case Contrast.HOST_VERSUS_TRAFFIC:
            pairing = _Pairing(Contender.COMPACT, Contender.ABOVE_MEAN)
        case Contrast.EXPOSURE_VERSUS_WINDOW:
            pairing = _Pairing(Contender.COMPACT, Contender.WINDOW)
        case Contrast.EXTERNAL_VERSUS_LOCAL:
            pairing = _Pairing(Contender.COMPACT, Contender.LOCAL_HOST)
        case Contrast.ONE_VERSUS_TWO:
            pairing = _Pairing(Contender.COMPACT, Contender.TWO_PEERS)
        case Contrast.COUNTS_VERSUS_SCORES:
            pairing = _Pairing(Contender.COMPACT, Contender.VOTE)
    return pairing


def _compact_variant(contender: Contender) -> CompactVariant:
    match contender:
        case Contender.TWO_PEERS:
            variant = CompactVariant(
                rule=GroupRule.DONOR, accounting=Accounting.EXPOSURE, donors=ItemCount(2)
            )
        case Contender.LOCAL_HOST:
            variant = CompactVariant(
                rule=GroupRule.LOCAL_HOST, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
            )
        case Contender.WINDOW:
            variant = CompactVariant(
                rule=GroupRule.DONOR, accounting=Accounting.WINDOW, donors=ItemCount(1)
            )
        case Contender.VOTE:
            variant = CompactVariant(
                rule=GroupRule.DONOR, accounting=Accounting.VOTE, donors=ItemCount(1)
            )
        case Contender.ABOVE_MEAN:
            variant = CompactVariant(
                rule=GroupRule.ABOVE_MEAN, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
            )
        case _:
            variant = study_config().compact.released
    return variant


def _forest_variant(contender: Contender) -> BudgetVariant:
    leaves = study_config().budget.leaves if contender is Contender.SMALL_FOREST else None
    rule = TeachingRule.PAIR if contender is Contender.SMALL_FOREST else TeachingRule.DONOR
    return BudgetVariant(rule=rule, leaves=leaves)


def covered(metrics: Mapping[OperatingPoint, Mapping[Metric, Share | None]]) -> Share:
    value = metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]
    if value is None:
        raise DataIntegrityError("A supported rotation has no matched coverage")
    return value


def _series(
    contender: Contender, compact: CompactReport, budget: BudgetReport
) -> dict[Rotation, Share]:
    if contender in {Contender.SMALL_FOREST, Contender.FULL_FOREST}:
        variant = _forest_variant(contender)
        return {
            result.rotation: covered(
                next(fit for fit in result.fits if fit.variant == variant).metrics
            )
            for result in budget.results
            if result.supported
        }
    compact_variant = _compact_variant(contender)
    return {
        result.rotation: covered(rotation_metrics(result, compact_variant))
        for result in compact.results
        if result.supported
    }


def paired_gain(leader: Mapping[Rotation, Share], rival: Mapping[Rotation, Share]) -> PairedGain:
    tolerance = study_config().evaluation.paired_tolerance
    differences = [leader[rotation] - rival[rotation] for rotation in leader]
    return PairedGain(
        mean_difference=CoverageDifference(fmean(differences)),
        median_difference=CoverageDifference(median(differences)),
        wins=ItemCount(sum(value > tolerance for value in differences)),
        losses=ItemCount(sum(value < -tolerance for value in differences)),
        ties=ItemCount(sum(abs(value) <= tolerance for value in differences)),
    )


def _by_recipient(
    series: Mapping[Contender, Mapping[Rotation, Share]],
) -> dict[Architecture, dict[Contender, Share]]:
    recipients = sorted({rotation.recipient for rotation in series[Contender.COMPACT]})
    return {
        recipient: {
            contender: Share(
                fmean(value for rotation, value in found.items() if rotation.recipient is recipient)
            )
            for contender, found in series.items()
        }
        for recipient in recipients
    }


def _contrast(
    contrast: Contrast, series: Mapping[Contender, Mapping[Rotation, Share]]
) -> PairedGain:
    pairing = _pairing(contrast)
    return paired_gain(series[pairing.leader], series[pairing.rival])


@step
def attribute(compact: CompactReport, budget: BudgetReport) -> AttributionReport:
    series = {contender: _series(contender, compact, budget) for contender in Contender}
    report = AttributionReport(
        contrasts={contrast: _contrast(contrast, series) for contrast in Contrast},
        recipients=_by_recipient(series),
    )
    emit(
        LogLevel.INFO,
        LogEvent.ATTRIBUTION_WRITTEN,
        {LogField.TOTAL: ItemCount(len(report.contrasts))},
    )
    return report
