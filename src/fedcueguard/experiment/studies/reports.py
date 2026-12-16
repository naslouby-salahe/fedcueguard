from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.evaluation.studies.attribution import attribute
from fedcueguard.experiment.compact import evaluate_compact
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.studies.budget import evaluate_budget
from fedcueguard.experiment.studies.federated import evaluate_federated
from fedcueguard.experiment.studies.forests import evaluate_forests
from fedcueguard.experiment.studies.pairing.faults import evaluate_faults
from fedcueguard.experiment.studies.pairing.guards import evaluate_guards
from fedcueguard.experiment.studies.sources.subsets import evaluate_subsets
from fedcueguard.paths import (
    attribution_report_path,
    budget_report_path,
    fault_report_path,
    federated_report_path,
    forest_report_path,
    guard_report_path,
    subset_report_path,
)
from fedcueguard.runtime.logs import stage
from fedcueguard.runtime.storage import write_record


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
def fault_study(programs: Programs, splits_report: SplitReport) -> None:
    write_record(fault_report_path(), evaluate_faults(programs, splits_report))


@stage
def federated_study(programs: Programs, splits_report: SplitReport) -> None:
    write_record(federated_report_path(), evaluate_federated(programs, splits_report))


@stage
def forest_study(programs: Programs, splits_report: SplitReport) -> None:
    write_record(forest_report_path(), evaluate_forests(programs, splits_report))


@stage
def guard_study(programs: Programs, splits_report: SplitReport) -> None:
    write_record(guard_report_path(), evaluate_guards(programs, splits_report))


@stage
def subset_study(programs: Programs, splits_report: SplitReport) -> None:
    senders = screen_senders(programs, splits_report)
    write_record(subset_report_path(), evaluate_subsets(programs, splits_report, senders))
