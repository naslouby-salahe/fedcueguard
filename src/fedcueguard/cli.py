import typer

from fedcueguard.config import runtime_settings, study_config
from fedcueguard.datasets.prepare import prepare_tables
from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.evaluate import evaluate_detectors
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.teach import teach_providers
from fedcueguard.paths import (
    doctor_report_path,
    evaluation_report_path,
    screen_report_path,
    split_report_path,
    teaching_report_path,
)
from fedcueguard.runtime.accelerator import verify_cuda
from fedcueguard.runtime.logs import configure_logging, prune_run_logs, stage, timed_run
from fedcueguard.runtime.provenance import record_run
from fedcueguard.runtime.resources import monitored_resources
from fedcueguard.runtime.storage import write_record
from fedcueguard.types import FedCueGuardError, LogVerbosity


@stage
def read_configuration() -> None:
    _ = runtime_settings()
    _ = study_config()


def prepare_run(context: typer.Context, verbosity: LogVerbosity = LogVerbosity.INFO) -> None:
    configure_logging(verbosity)
    read_configuration()
    prune_run_logs()
    record_run()
    context.with_resource(monitored_resources())
    context.with_resource(timed_run())


app = typer.Typer(add_completion=False, no_args_is_help=True, callback=prepare_run)


@stage
def doctor() -> None:
    verify_cuda()
    write_record(doctor_report_path(), verify_development_data())


@stage
def prepare() -> None:
    prepare_tables()
    _ = verify_development_data()


@stage
def splits() -> None:
    _ = verify_development_data()
    write_record(split_report_path(), reproduce_splits(load_programs()))


@stage
def screen() -> None:
    _ = verify_development_data()
    programs = load_programs()
    write_record(screen_report_path(), screen_senders(programs, reproduce_splits(programs)))


@stage
def teach() -> None:
    _ = verify_development_data()
    programs = load_programs()
    splits_report = reproduce_splits(programs)
    senders = screen_senders(programs, splits_report)
    write_record(teaching_report_path(), teach_providers(programs, splits_report, senders))


@stage
def evaluate() -> None:
    _ = verify_development_data()
    programs = load_programs()
    splits_report = reproduce_splits(programs)
    senders = screen_senders(programs, splits_report)
    teaching = teach_providers(programs, splits_report, senders)
    write_record(teaching_report_path(), teaching)
    write_record(evaluation_report_path(), evaluate_detectors(programs, splits_report, teaching))


for _command in (doctor, prepare, splits, screen, teach, evaluate):
    app.command()(_command)


def main() -> None:
    try:
        app()
    except FedCueGuardError as error:
        raise SystemExit(f"{type(error).__name__}: {error}") from error
