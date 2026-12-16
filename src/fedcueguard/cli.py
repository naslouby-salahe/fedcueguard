import typer

from fedcueguard.config import DataConfig, load_config
from fedcueguard.datasets import verify_development_data
from fedcueguard.paths import data_config_path, doctor_report_path
from fedcueguard.runtime.accelerator import verify_cuda
from fedcueguard.runtime.logs import configure_logging, stage
from fedcueguard.runtime.resources import monitored_resources
from fedcueguard.runtime.storage import write_record
from fedcueguard.types import FedCueGuardError, LogVerbosity


def prepare_run(context: typer.Context, verbosity: LogVerbosity = LogVerbosity.INFO) -> None:
    configure_logging(verbosity)
    context.with_resource(monitored_resources())


app = typer.Typer(add_completion=False, no_args_is_help=True, callback=prepare_run)


@stage
def doctor() -> None:
    verify_cuda()
    config = load_config(data_config_path(), DataConfig)
    verify_development_data(config)
    write_record(doctor_report_path(), config)


for _command in (doctor,):
    app.command()(_command)


def main() -> None:
    try:
        app()
    except FedCueGuardError as error:
        raise SystemExit(f"{type(error).__name__}: {error}") from error
