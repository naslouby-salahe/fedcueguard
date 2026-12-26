from collections.abc import Sequence
from dataclasses import dataclass

from fedcueguard.evaluation.compact import CompactReport, layout_means
from fedcueguard.evaluation.studies.budget import BudgetReport
from fedcueguard.evaluation.studies.federated import FederatedReport
from fedcueguard.evaluation.studies.forests import ForestReport
from fedcueguard.evaluation.studies.sources.enrichment import EnrichmentReport
from fedcueguard.evaluation.studies.sources.subsets import SubsetReport
from fedcueguard.reporting.reports import Reports
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BudgetVariant,
    CompactVariant,
    CoverageDifference,
    EnrichmentVariant,
    FederatedVariant,
    FitMetrics,
    ForestVariant,
    ResultStudy,
    Rotation,
    RowField,
    Share,
    SubsetVariant,
    Switch,
    TableFormat,
    TableText,
    Unit,
    VariantLabel,
)


@dataclass(frozen=True, slots=True)
class Cell:
    study: ResultStudy
    label: VariantLabel
    rotation: Rotation
    supported: Switch
    fits: tuple[FitMetrics, ...]


def compact_label(variant: CompactVariant) -> VariantLabel:
    return VariantLabel(f"{variant.rule}_{variant.accounting}_{variant.donors}")


def forest_label(variant: ForestVariant) -> VariantLabel:
    return VariantLabel(f"{variant.rule}_{variant.pooling}")


def budget_label(variant: BudgetVariant) -> VariantLabel:
    return VariantLabel(f"{variant.rule}_{variant.leaves}")


def federated_label(variant: FederatedVariant) -> VariantLabel:
    return VariantLabel(f"{variant.learner}_{variant.rule}")


def subset_label(variant: SubsetVariant) -> VariantLabel:
    sites = TableFormat.JOIN.join(f"{site}" for site in variant.sites)
    return VariantLabel(f"{variant.rule}_{sites}")


def enrichment_label(variant: EnrichmentVariant) -> VariantLabel:
    return VariantLabel(f"{variant.series}_{variant.positives}_{variant.arm}")


def compact_cells(report: CompactReport) -> list[Cell]:
    return [
        Cell(
            ResultStudy.COMPACT,
            compact_label(fit.variant),
            result.rotation,
            result.supported,
            tuple(layout.metrics for layout in fit.layouts),
        )
        for result in report.results
        for fit in result.fits
    ]


def forest_cells(report: ForestReport) -> list[Cell]:
    return [
        Cell(
            ResultStudy.FORESTS,
            forest_label(item.variant),
            result.rotation,
            result.supported,
            item.fits,
        )
        for result in report.results
        for item in result.results
    ]


def budget_cells(report: BudgetReport) -> list[Cell]:
    return [
        Cell(
            ResultStudy.BUDGET,
            budget_label(fit.variant),
            result.rotation,
            result.supported,
            (fit.metrics,),
        )
        for result in report.results
        for fit in result.fits
    ]


def federated_cells(report: FederatedReport) -> list[Cell]:
    return [
        Cell(
            ResultStudy.FEDERATED,
            federated_label(item.variant),
            result.rotation,
            result.supported,
            item.fits,
        )
        for result in report.results
        for item in result.results
    ]


def subset_cells(report: SubsetReport) -> list[Cell]:
    return [
        Cell(
            ResultStudy.SUBSETS,
            subset_label(item.variant),
            result.rotation,
            result.supported,
            item.fits,
        )
        for result in report.results
        for item in result.results
    ]


def enrichment_cells(report: EnrichmentReport) -> list[Cell]:
    return [
        Cell(
            ResultStudy.ENRICHMENT,
            enrichment_label(item.variant),
            result.rotation,
            result.supported,
            item.fits,
        )
        for result in report.results
        for item in result.results
    ]


def percent(value: Share | CoverageDifference | None) -> TableText:
    if value is None:
        return TableText(TableFormat.NOT_AVAILABLE)
    return TableText(f"{value * Unit.PERCENT:.6f}")


def _columns(cell: Cell) -> list[TableText]:
    return [
        TableText(f"{point}_{metric}")
        for point, metrics in layout_means(cell.fits).items()
        for metric in metrics
    ]


def _row(cell: Cell) -> list[TableText]:
    means = layout_means(cell.fits)
    return [
        TableText(cell.study),
        TableText(cell.label),
        TableText(f"{cell.rotation.seed}"),
        TableText(cell.rotation.recipient),
        TableText(f"{cell.supported}"),
        TableText(f"{len(cell.fits)}"),
        *[percent(value) for metrics in means.values() for value in metrics.values()],
    ]


def join_rows(lines: Sequence[Sequence[TableText]]) -> TableText:
    return TableText(
        TableFormat.NEWLINE.join(TableFormat.DELIMITER.join(line) for line in lines)
        + TableFormat.NEWLINE
    )


def all_cells(reports: Reports) -> list[Cell]:
    return [
        *compact_cells(reports.compact),
        *forest_cells(reports.forests),
        *budget_cells(reports.budget),
        *federated_cells(reports.federated),
        *subset_cells(reports.subsets),
        *enrichment_cells(reports.enrichment),
    ]


@step
def render_rotation_metrics(cells: Sequence[Cell]) -> TableText:
    header = [TableText(field) for field in RowField] + _columns(cells[0])
    return join_rows([header, *[_row(cell) for cell in cells if cell.fits]])
