import typer

from fedcueguard.config import load_data_config
from fedcueguard.datasets import verify_development_data
from fedcueguard.paths import data_config_path, doctor_report_path
from fedcueguard.runtime.logs import configure_logging, stage
from fedcueguard.runtime.resources import monitored_resources
from fedcueguard.runtime.storage import write_record
from fedcueguard.types import (
    ComputeProfile,
    DurationSeconds,
    ExitStatus,
    FedCueGuardError,
    LogVerbosity,
    Monitoring,
)


def prepare_run(context: typer.Context, verbosity: LogVerbosity = LogVerbosity.INFO) -> None:
    configure_logging(verbosity)
    interval = DurationSeconds(Monitoring.INTERVAL_SECONDS)
    context.with_resource(monitored_resources(interval))


app = typer.Typer(add_completion=False, no_args_is_help=True, callback=prepare_run)


@stage
def doctor(compute: ComputeProfile = ComputeProfile.FULL) -> None:
    config = load_data_config(data_config_path())
    verify_development_data(config, compute)
    write_record(doctor_report_path(), config)


for _command in (doctor,):
    app.command()(_command)


def main() -> None:
    try:
        app()
    except FedCueGuardError as error:
        raise SystemExit(ExitStatus.FAILURE) from error
