import json

from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.paths import prepared_file
from fedcueguard.types import LogEvent, PreparedTable
from tests.support.tables import (
    DATASET,
    population,
    settings,
    true_manifests,
    write_tables,
)


def _events(output: str, event: LogEvent) -> list[dict[str, str]]:
    lines = [line for line in output.splitlines() if line.startswith("{")]
    records: list[dict[str, str]] = [json.loads(line) for line in lines]
    return [record for record in records if record["event"] == event]


def test_every_run_ends_with_the_time_spent_in_each_operation() -> None:
    programs = population(200)
    write_tables(programs, settings(programs, true_manifests(programs)))
    result = CliRunner().invoke(app, ["screen"])
    assert result.exit_code == 0, result.output
    timings = {entry["operation"]: entry for entry in _events(result.output, LogEvent.TIMING)}
    screened = timings["fedcueguard.core.sender.screen_sender"]
    assert (screened["calls"], screened["seconds"] != "") == (12, True)
    assert "fedcueguard.experiment.screen.screen_senders" in timings
    (finished,) = _events(result.output, LogEvent.RUN_FINISHED)
    assert float(finished["seconds"]) > 0


def test_a_failed_run_is_timed_too() -> None:
    prepared_file(DATASET, PreparedTable.HASHES).unlink()
    result = CliRunner().invoke(app, ["doctor"])
    assert result.exit_code != 0
    assert _events(result.output, LogEvent.TIMING)
    assert _events(result.output, LogEvent.RUN_FINISHED)
