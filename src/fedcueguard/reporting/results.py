from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.experiment.adaptive.comparison import evaluate_baselines
from fedcueguard.experiment.adaptive.programs import evaluate_programs
from fedcueguard.experiment.adaptive.residual_fit import evaluate_residual
from fedcueguard.experiment.studies.extensions.reports import build_extension_report
from fedcueguard.paths import (
    baseline_report_path,
    program_report_path,
    residual_report_path,
)
from fedcueguard.reporting.diagnostics import write_results as write_diagnostics
from fedcueguard.reporting.paper.publish import publish
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.storage import write_record
from fedcueguard.types import (
    ExtensionTarget,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    PublicationScope,
)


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


@stage
def publish_results(scope: PublicationScope) -> None:
    publish(scope)


@stage
def baseline_study(programs: Programs, splits: SplitReport) -> None:
    write_record(baseline_report_path(), evaluate_baselines(programs, splits))


@stage
def write_results(programs: Programs, splits: SplitReport) -> None:
    write_diagnostics(programs, splits)
