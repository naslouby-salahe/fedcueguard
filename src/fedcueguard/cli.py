import typer

from fedcueguard.config import load_data_config
from fedcueguard.datasets import verify_development_data
from fedcueguard.logs import configure_logging, stage
from fedcueguard.paths import data_config_path, doctor_report_path
from fedcueguard.storage import write_record
from fedcueguard.types import ExitStatus, FedCueGuardError

app = typer.Typer(add_completion=False, no_args_is_help=True, callback=configure_logging)


@stage
def doctor() -> None:
    config = load_data_config(data_config_path())
    verify_development_data(config)
    write_record(doctor_report_path(), config)


for _command in (doctor,):
    app.command()(_command)


def main() -> None:
    try:
        app()
    except FedCueGuardError as error:
        raise SystemExit(ExitStatus.FAILURE) from error
