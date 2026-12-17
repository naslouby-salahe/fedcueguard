from fedcueguard.datasets.programs import Programs, load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitReport, reproduce_splits
from fedcueguard.experiment.compact import evaluate_compact
from fedcueguard.experiment.evaluate import evaluate_detectors
from fedcueguard.experiment.exchange import run_exchanges
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.studies.costs import measure_costs
from fedcueguard.experiment.studies.sources.enrichment import evaluate_enrichment
from fedcueguard.experiment.studies.sources.subsets import evaluate_subsets
from fedcueguard.experiment.studies.uncertainty import evaluate_uncertainty
from fedcueguard.experiment.teach import TeachingReport, teach_providers
from fedcueguard.paths import (
    compact_report_path,
    cost_report_path,
    doctor_report_path,
    enrichment_report_path,
    evaluation_report_path,
    exchange_report_path,
    screen_report_path,
    split_report_path,
    subset_report_path,
    teaching_report_path,
    uncertainty_report_path,
)
from fedcueguard.runtime.logs import stage
from fedcueguard.runtime.storage import write_record


@stage
def doctor_study() -> None:
    write_record(doctor_report_path(), verify_development_data())


@stage
def split_study() -> None:
    _ = verify_development_data()
    write_record(split_report_path(), reproduce_splits(load_programs()))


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
def uncertainty_study(programs: Programs, splits_report: SplitReport) -> None:
    teaching = teach_study(programs, splits_report)
    write_record(uncertainty_report_path(), evaluate_uncertainty(programs, splits_report, teaching))


@stage
def compact_study(programs: Programs, splits_report: SplitReport) -> None:
    senders = screen_senders(programs, splits_report)
    write_record(compact_report_path(), evaluate_compact(programs, splits_report, senders))


@stage
def subset_study(programs: Programs, splits_report: SplitReport) -> None:
    senders = screen_senders(programs, splits_report)
    write_record(subset_report_path(), evaluate_subsets(programs, splits_report, senders))


@stage
def enrichment_study(programs: Programs, splits_report: SplitReport) -> None:
    senders = screen_senders(programs, splits_report)
    write_record(enrichment_report_path(), evaluate_enrichment(programs, splits_report, senders))


@stage
def cost_study(programs: Programs, splits_report: SplitReport) -> None:
    senders = screen_senders(programs, splits_report)
    write_record(cost_report_path(), measure_costs(programs, splits_report, senders))
