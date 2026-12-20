from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.experiment.adaptive.programs import evaluate_programs
from fedcueguard.experiment.adaptive.residual_fit import evaluate_residual
from fedcueguard.experiment.pipeline import (
    compact_study,
    cost_study,
    enrichment_study,
    subset_study,
    uncertainty_study,
)
from fedcueguard.experiment.studies.extensions.reports import build_extension_report
from fedcueguard.experiment.studies.reports import (
    attribution_study,
    budget_study,
    fault_study,
    federated_study,
    forest_study,
    guard_study,
)
from fedcueguard.paths import program_report_path, residual_report_path, result_path
from fedcueguard.reporting.reports import load_reports
from fedcueguard.reporting.summary import render_summaries
from fedcueguard.reporting.tables import all_cells, render_rotation_metrics
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.storage import write_record, write_text
from fedcueguard.types import (
    ArtifactName,
    ExtensionTarget,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
)


def _run_studies(programs: Programs, splits: SplitReport) -> None:
    compact_study(programs, splits)
    forest_study(programs, splits)
    budget_study(programs, splits)
    federated_study(programs, splits)
    subset_study(programs, splits)
    enrichment_study(programs, splits)
    attribution_study(programs, splits)
    uncertainty_study(programs, splits)
    fault_study(programs, splits)
    guard_study(programs, splits)
    cost_study(programs, splits)


@stage
def write_results(programs: Programs, splits: SplitReport) -> None:
    _run_studies(programs, splits)
    reports = load_reports()
    cells = all_cells(reports)
    write_text(result_path(ArtifactName.ROTATION_METRICS), render_rotation_metrics(cells))
    for artifact in render_summaries(reports):
        write_text(result_path(artifact.name), artifact.text)
    emit(LogLevel.INFO, LogEvent.RESULTS_WRITTEN, {LogField.TOTAL: ItemCount(len(cells))})


@stage
def extension_study(programs: Programs, splits: SplitReport, target: ExtensionTarget) -> None:
    output = build_extension_report(programs, splits, target)
    write_record(output.path, output.record)
    emit(LogLevel.INFO, output.event, {LogField.TOTAL: output.total})


@stage
def residual_study(programs: Programs, splits: SplitReport) -> None:
    report = evaluate_residual(programs, splits)
    write_record(residual_report_path(), report)
    emit(LogLevel.INFO, LogEvent.RESULTS_WRITTEN, {LogField.TOTAL: ItemCount(len(report.fits))})


@stage
def program_study(programs: Programs, splits: SplitReport) -> None:
    report = evaluate_programs(programs, splits)
    write_record(program_report_path(), report)
    emit(LogLevel.INFO, LogEvent.RESULTS_WRITTEN, {LogField.TOTAL: ItemCount(len(report.fits))})
