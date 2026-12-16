import numpy as np
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config
from fedcueguard.experiment.teach import TeachingReport
from fedcueguard.paths import teaching_report_path
from fedcueguard.types import LogEvent, TargetSource
from tests.support.tables import population, settings, true_manifests, write_tables


def test_every_provider_of_every_split_gets_one_target_and_reruns_reuse_it() -> None:
    programs = population(200)
    write_tables(programs, settings(programs, true_manifests(programs)))
    first = CliRunner().invoke(app, ["teach"])
    second = CliRunner().invoke(app, ["teach"])
    assert (first.exit_code, second.exit_code) == (0, 0), first.output
    report = load_config(teaching_report_path(), TeachingReport)
    providers = {(item.provider.rotation.recipient, item.provider.lab) for item in report.results}
    assert len(providers) == len(report.results) == 12
    assert all(item.provider.lab not in item.peers for item in report.results)
    partitions = sum(item.outcome.source is TargetSource.PARTITION for item in report.results)
    assert report.accepted == partitions
    for item in report.results:
        target = np.array(item.outcome.target)
        assert abs(np.mean(target, dtype=np.float64)) < 1e-9
    assert LogEvent.TARGETS_BUILT in first.output
    assert '"operation": "teaching"' in second.output
