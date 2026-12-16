import typer

from fedcueguard.config import data_config, design_config, runtime_settings
from fedcueguard.datasets import load_programs, verify_development_data
from fedcueguard.paths import doctor_report_path, screen_report_path, split_report_path
from fedcueguard.runtime.accelerator import verify_cuda
from fedcueguard.runtime.logs import configure_logging, stage
from fedcueguard.runtime.resources import monitored_resources
from fedcueguard.runtime.storage import write_record
from fedcueguard.sender import screen_senders
from fedcueguard.splits import reproduce_splits
from fedcueguard.types import FedCueGuardError, LogVerbosity


@stage
def read_configuration() -> None:
    _ = runtime_settings()
    _ = data_config()
    _ = design_config()


def prepare_run(context: typer.Context, verbosity: LogVerbosity = LogVerbosity.INFO) -> None:
    configure_logging(verbosity)
    read_configuration()
    context.with_resource(monitored_resources())


app = typer.Typer(add_completion=False, no_args_is_help=True, callback=prepare_run)


@stage
def doctor() -> None:
    verify_cuda()
    write_record(doctor_report_path(), verify_development_data())


@stage
def splits() -> None:
    _ = verify_development_data()
    write_record(split_report_path(), reproduce_splits(load_programs()))


@stage
def screen() -> None:
    _ = verify_development_data()
    programs = load_programs()
    write_record(screen_report_path(), screen_senders(programs, reproduce_splits(programs)))


for _command in (doctor, splits, screen):
    app.command()(_command)


def main() -> None:
    try:
        app()
    except FedCueGuardError as error:
        raise SystemExit(f"{type(error).__name__}: {error}") from error
