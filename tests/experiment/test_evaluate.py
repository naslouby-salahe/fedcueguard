from statistics import fmean

import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config
from fedcueguard.evaluation.summary import EvaluationReport
from fedcueguard.paths import evaluation_report_path
from fedcueguard.types import Architecture, ComparisonRule, LogEvent, Metric, OperatingPoint
from tests.support.tables import settings, with_rules, write_reproducible_tables, write_tables

MATCHED = OperatingPoint.RANKING


def _report() -> EvaluationReport:
    return load_config(evaluation_report_path(), EvaluationReport)


def test_every_provider_gets_a_detector_and_reruns_reuse_the_fits() -> None:
    _ = write_reproducible_tables()
    first = CliRunner().invoke(app, ["evaluate"])
    original = _report()
    second = CliRunner().invoke(app, ["evaluate"])
    assert (first.exit_code, second.exit_code) == (0, 0), first.output
    assert _report() == original
    providers = {(item.provider.rotation.recipient, item.provider.lab) for item in original.results}
    assert len(providers) == len(original.results) == original.supported_fits == 12
    rotations: dict[str, list[float]] = {}
    ensembles: dict[str, set[float]] = {}
    for item in original.results:
        assert set(item.metrics) == set(ComparisonRule)
        assert all(set(found) == set(OperatingPoint) for found in item.metrics.values())
        ours = item.metrics[ComparisonRule.FEDCUEGUARD][MATCHED][Metric.MATCHED_COVERAGE]
        shared = item.metrics[ComparisonRule.SHARED_ENSEMBLE][MATCHED][Metric.MATCHED_COVERAGE]
        assert ours is not None
        assert shared is not None
        rotations.setdefault(item.provider.rotation.recipient, []).append(ours)
        ensembles.setdefault(item.provider.rotation.recipient, set()).add(shared)
    assert all(len(values) == 1 for values in ensembles.values())
    summary = original.rules[ComparisonRule.FEDCUEGUARD]
    mean = summary.means[MATCHED][Metric.MATCHED_COVERAGE]
    assert mean == pytest.approx(fmean(map(fmean, rotations.values())))
    assert summary.weakest_provider_coverage == pytest.approx(fmean(map(min, rotations.values())))
    assert set(original.gains) == set(ComparisonRule) - {ComparisonRule.FEDCUEGUARD}
    assert set(original.gains_by_provider) == set(original.providers) == set(Architecture)
    assert set(original.recipients) == set(Architecture)
    assert LogEvent.DETECTORS_EVALUATED in first.output
    assert '"operation": "fits"' in second.output
    assert '"operation": "rule_targets"' in second.output


def test_a_rotation_with_too_few_groups_is_reported_but_not_averaged() -> None:
    programs, manifests = write_reproducible_tables()
    document = settings(programs, manifests)
    write_tables(programs, with_rules(document, "evaluation", {"support_minimum": 10_000}))
    assert CliRunner().invoke(app, ["evaluate"]).exit_code == 0
    report = _report()
    assert (report.supported_fits, report.rules, report.gains) == (0, {}, {})
    assert len(report.results) == 12


def test_calibrated_results_appear_once_there_are_enough_calibration_runs() -> None:
    programs, manifests = write_reproducible_tables()
    document = settings(programs, manifests)
    write_tables(programs, with_rules(document, "calibration", {"alert_rate": 0.5}))
    result = CliRunner().invoke(app, ["evaluate"])
    assert result.exit_code == 0, result.output
    ours = _report().rules[ComparisonRule.FEDCUEGUARD]
    assert set(ours.means[OperatingPoint.MARGINAL]) == {
        Metric.FALSE_ALERTS,
        Metric.COVERAGE,
        Metric.ANY_HIT,
    }
    assert OperatingPoint.MARGINAL in ours.above_alert_rate
    assert '"calibrated_coverage"' in result.output
