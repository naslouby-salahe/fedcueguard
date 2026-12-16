import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.paths import compact_report_path
from fedcueguard.types import Architecture, GroupRule, LogEvent
from tests.support import tables
from tests.support.tables import settings, true_manifests, with_rules, write_tables


def _signed_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    original = tables.program_arrays

    def signed(programs: list[tables.Program]) -> tuple[tables.Arrays, tables.Arrays]:
        found, windows = original(programs)
        windows["W"] = windows["W"] - len(programs)
        return found, windows

    monkeypatch.setattr(tables, "program_arrays", signed)
    programs = tables.population(200)
    manifests = true_manifests(programs)
    document = with_rules(settings(programs, manifests), "calibration", {"alert_rate": 0.5})
    write_tables(programs, document)


def test_every_rotation_is_scored_for_every_variant_and_layout_and_reruns_reuse_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _signed_windows(monkeypatch)
    first = CliRunner().invoke(app, ["compact"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["compact"])
    report = load_config(compact_report_path(), CompactReport)
    rules = study_config().compact
    assert len(report.results) == 4
    assert LogEvent.COMPACT_EVALUATED in first.output
    assert '"operation": "compact"' in second.output
    assert [summary.variant for summary in report.variants] == list(rules.variants)
    for result in report.results:
        assert [fit.variant for fit in result.fits] == list(rules.variants)
        assert all(len(fit.layouts) == rules.layouts for fit in result.fits)
        assert 0 <= result.donors_used <= len(Architecture) - 1
    donor = next(summary for summary in report.variants if summary.variant.rule is GroupRule.DONOR)
    assert donor.size.smallest > 0
    assert np.isfinite(donor.size.mean_upload)
