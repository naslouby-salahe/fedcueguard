import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.evaluation.studies.pairing.faults import FaultReport
from fedcueguard.experiment.studies.pairing.faults import corrupted_view
from fedcueguard.paths import fault_report_path
from fedcueguard.protocol.donor import SiteView
from fedcueguard.types import (
    Architecture,
    FaultArm,
    FaultVariant,
    ItemCount,
    LogEvent,
    Repetition,
    Rotation,
    RotationLab,
    Seed,
)
from tests.support.tables import write_signed_tables

ROTATION = Rotation(seed=Seed(41), recipient=Architecture.ARM)
FITS = {1: 9, 2: 9, 3: 3}


def test_a_corrupted_site_keeps_its_traffic_and_permutes_whole_host_rows() -> None:
    generator = np.random.default_rng(3)
    cue = generator.random(12)
    hosts = generator.integers(0, 2, size=(12, 5)).astype(np.float64)
    view = SiteView(Architecture.X86, cue, hosts, fixed_point_moment(cue, hosts))
    found = corrupted_view(view, ROTATION, Repetition(1))
    lab = RotationLab(rotation=ROTATION, lab=Architecture.X86)
    stream = [
        ROTATION.seed,
        lab.recipient_position(),
        lab.lab_position(),
        study_config().faults.stream,
        1,
    ]
    np.testing.assert_array_equal(found.cue, cue)
    np.testing.assert_array_equal(found.hosts, np.random.default_rng(stream).permutation(hosts))
    np.testing.assert_array_equal(found.moment, fixed_point_moment(cue, found.hosts))
    assert found.lab is view.lab
    np.testing.assert_array_equal(np.sort(found.hosts, axis=0), np.sort(hosts, axis=0))


def test_every_fault_arm_is_fitted_for_each_source_count_and_reruns_reuse_the_fits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    first = CliRunner().invoke(app, ["faults"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["faults"])
    assert LogEvent.FAULTS_EVALUATED in first.output
    assert LogEvent.RESULT_REUSED in second.output
    report = load_config(fault_report_path(), FaultReport)
    expected = [
        FaultVariant(arm=arm, corrupted=ItemCount(count))
        for count in study_config().faults.corrupted
        for arm in FaultArm
    ]
    assert [summary.variant for summary in report.variants] == expected
    assert len(report.results) == 4
    for result in report.results:
        assert [item.variant for item in result.results] == expected
        for item in result.results:
            assert len(item.fits) == FITS[item.variant.corrupted]
