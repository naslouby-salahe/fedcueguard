from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.evaluation.attribution import attribute
from fedcueguard.experiment.compact import evaluate_compact
from fedcueguard.experiment.evaluate import evaluate_detectors
from fedcueguard.experiment.exchange import run_exchanges
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.studies.budget import evaluate_budget
from fedcueguard.experiment.studies.federated import evaluate_federated
from fedcueguard.experiment.studies.forests import evaluate_forests
from fedcueguard.experiment.teach import TeachingReport, teach_providers
from fedcueguard.paths import (
    attribution_report_path,
    budget_report_path,
    compact_report_path,
    evaluation_report_path,
    exchange_report_path,
    federated_report_path,
    forest_report_path,
    screen_report_path,
    teaching_report_path,
)
from fedcueguard.runtime.logs import stage
from fedcueguard.runtime.storage import write_record


@stage
def screen_study(programs: Programs, splits_report: SplitReport) -> None:
    write_record(screen_report_path(), screen_senders(programs, splits_report))


@stage
def teach_study(programs: Programs, splits_report: SplitReport) -> TeachingReport:
    senders = screen_senders(programs, splits_report)
    teaching = teach_providers(programs, splits_report, senders)
    write_record(teaching_report_path(), teaching)
    return teaching


@stage
def evaluate_study(programs: Programs, splits_report: SplitReport) -> None:
    teaching = teach_study(programs, splits_report)
    write_record(evaluation_report_path(), evaluate_detectors(programs, splits_report, teaching))


@stage
def exchange_study(programs: Programs, splits_report: SplitReport) -> None:
    teaching = teach_study(programs, splits_report)
    write_record(exchange_report_path(), run_exchanges(programs, splits_report, teaching))


@stage
def attribution_study(programs: Programs, splits_report: SplitReport) -> None:
    senders = screen_senders(programs, splits_report)
    compact = evaluate_compact(programs, splits_report, senders)
    budget = evaluate_budget(programs, splits_report, senders)
    write_record(attribution_report_path(), attribute(compact, budget))


@stage
def budget_study(programs: Programs, splits_report: SplitReport) -> None:
    senders = screen_senders(programs, splits_report)
    write_record(budget_report_path(), evaluate_budget(programs, splits_report, senders))


@stage
def federated_study(programs: Programs, splits_report: SplitReport) -> None:
    write_record(federated_report_path(), evaluate_federated(programs, splits_report))


@stage
def forest_study(programs: Programs, splits_report: SplitReport) -> None:
    write_record(forest_report_path(), evaluate_forests(programs, splits_report))


@stage
def compact_study(programs: Programs, splits_report: SplitReport) -> None:
    senders = screen_senders(programs, splits_report)
    write_record(compact_report_path(), evaluate_compact(programs, splits_report, senders))
