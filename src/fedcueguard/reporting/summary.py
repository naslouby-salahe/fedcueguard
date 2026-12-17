from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from fedcueguard.evaluation.studies.costs import Spread
from fedcueguard.evaluation.summary import PairedGain
from fedcueguard.reporting.reports import Reports
from fedcueguard.reporting.tables import (
    budget_label,
    compact_label,
    enrichment_label,
    federated_label,
    forest_label,
    join_rows,
    percent,
    subset_label,
)
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ArtifactName,
    Contrast,
    CostQuantity,
    GainColumn,
    IntervalColumn,
    Means,
    ResultStudy,
    RowField,
    SpreadColumn,
    TableText,
    VariantLabel,
)


@dataclass(frozen=True, slots=True)
class Artifact:
    name: ArtifactName
    text: TableText


@dataclass(frozen=True, slots=True)
class Mean:
    study: ResultStudy
    label: VariantLabel
    means: Means


def _means(reports: Reports) -> list[Mean]:
    return [
        *[
            Mean(ResultStudy.COMPACT, compact_label(item.variant), item.means)
            for item in reports.compact.variants
        ],
        *[
            Mean(ResultStudy.FORESTS, forest_label(item.variant), item.means)
            for item in reports.forests.variants
        ],
        *[
            Mean(ResultStudy.BUDGET, budget_label(item.variant), item.means)
            for item in reports.budget.variants
        ],
        *[
            Mean(ResultStudy.FEDERATED, federated_label(item.variant), item.means)
            for item in reports.federated.variants
        ],
        *[
            Mean(ResultStudy.SUBSETS, subset_label(item.variant), item.means)
            for item in reports.subsets.variants
        ],
        *[
            Mean(ResultStudy.ENRICHMENT, enrichment_label(item.variant), item.means)
            for item in reports.enrichment.variants
        ],
    ]


def _mean_table(means: Sequence[Mean]) -> TableText:
    columns = [
        TableText(f"{point}_{metric}")
        for point, metrics in means[0].means.items()
        for metric in metrics
    ]
    header = [TableText(RowField.STUDY), TableText(RowField.VARIANT)]
    rows = [
        [
            TableText(item.study),
            TableText(item.label),
            *[
                percent(item.means[point].get(metric))
                for point, metrics in means[0].means.items()
                for metric in metrics
            ],
        ]
        for item in means
    ]
    return join_rows([header + columns, *rows])


def _gain_row(name: TableText, gain: PairedGain) -> list[TableText]:
    return [
        name,
        percent(gain.mean_difference),
        percent(gain.median_difference),
        TableText(f"{gain.wins}"),
        TableText(f"{gain.losses}"),
        TableText(f"{gain.ties}"),
    ]


def _contrast_table(reports: Reports) -> TableText:
    contrasts: Mapping[Contrast, PairedGain] = reports.attribution.contrasts
    rows = [_gain_row(TableText(contrast), gain) for contrast, gain in contrasts.items()] + [
        _gain_row(
            TableText(f"enrichment_{item.series}_{item.positives}"),
            item.gain,
        )
        for item in reports.enrichment.contrasts
    ]
    return join_rows([[TableText(column) for column in GainColumn], *rows])


def _interval_table(reports: Reports) -> TableText:
    rows = [
        [
            TableText(row.group),
            TableText(row.rule),
            TableText(f"{row.fits}"),
            percent(row.mean),
            percent(row.median),
            percent(row.lower),
            percent(row.upper),
        ]
        for row in reports.uncertainty.rows
    ]
    return join_rows([[TableText(column) for column in IntervalColumn], *rows])


def _spread(reports: Reports, quantity: CostQuantity) -> Spread:
    costs = reports.costs
    match quantity:
        case CostQuantity.DETECTOR_BYTES:
            return costs.detector_bytes
        case CostQuantity.UPLOAD_BYTES:
            return costs.upload_bytes
        case CostQuantity.DECODED_BYTES:
            return costs.decoded_bytes
        case CostQuantity.WINDOW_MICROSECONDS:
            return costs.window_microseconds
        case CostQuantity.FIT_SECONDS:
            return costs.fit_seconds
        case CostQuantity.PROTOCOL_SECONDS:
            return costs.protocol_seconds


def _cost_row(reports: Reports, quantity: CostQuantity) -> list[TableText]:
    spread = _spread(reports, quantity)
    return [
        TableText(quantity),
        *[
            TableText(f"{value:.6f}")
            for value in (spread.smallest, spread.median, spread.mean, spread.largest)
        ],
    ]


def _cost_table(reports: Reports) -> TableText:
    rows = [_cost_row(reports, quantity) for quantity in CostQuantity]
    return join_rows([[TableText(column) for column in SpreadColumn], *rows])


@step
def render_summaries(reports: Reports) -> list[Artifact]:
    return [
        Artifact(ArtifactName.VARIANT_MEANS, _mean_table(_means(reports))),
        Artifact(ArtifactName.CONTRASTS, _contrast_table(reports)),
        Artifact(ArtifactName.UNCERTAINTY_INTERVALS, _interval_table(reports)),
        Artifact(ArtifactName.COST_TABLE, _cost_table(reports)),
    ]
