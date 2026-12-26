import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.forests import ForestReport
from fedcueguard.evaluation.summary import EvaluationReport
from fedcueguard.paths import evaluation_report_path, forest_report_path
from fedcueguard.types import (
    Architecture,
    ComparisonRule,
    ForestVariant,
    LogEvent,
    Pooling,
    TeachingRule,
)
from tests.support.tables import write_signed_tables


def _variant(rule: TeachingRule, pooling: Pooling) -> ForestVariant:
    return ForestVariant(rule=rule, pooling=pooling)


def test_every_rule_is_pooled_every_way_and_matches_the_evaluation_where_they_overlap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    first = CliRunner().invoke(app, ["forests"])
    assert first.exit_code == 0, first.output
    assert CliRunner().invoke(app, ["evaluate"]).exit_code == 0
    second = CliRunner().invoke(app, ["forests"])
    assert LogEvent.FORESTS_EVALUATED in first.output
    assert LogEvent.RESULT_REUSED in second.output
    report = load_config(forest_report_path(), ForestReport)
    evaluation = load_config(evaluation_report_path(), EvaluationReport)
    study = study_config().forest_study
    assert len(report.results) == 4
    assert len(report.variants) == len(study.rules) * len(study.poolings)
    counts = {Pooling.INDIVIDUAL: 3, Pooling.SHARED: 1, Pooling.PERSONALIZED: 3, Pooling.POOLED: 1}
    pairs = {
        TeachingRule.RANKS: ComparisonRule.LOCAL_RANKS,
        TeachingRule.LOCAL: ComparisonRule.LOCAL_GROUPING,
    }
    for result in report.results:
        assert len(result.results) == len(report.variants)
        for item in result.results:
            assert len(item.fits) == counts[item.variant.pooling]
        labs = [lab for lab in Architecture if lab is not result.rotation.recipient]
        fits = [fit for fit in evaluation.results if fit.provider.rotation == result.rotation]
        for rule, comparison in pairs.items():
            found = next(
                item
                for item in result.results
                if item.variant == _variant(rule, Pooling.INDIVIDUAL)
            )
            for lab, metrics in zip(labs, found.fits, strict=True):
                expected = next(fit for fit in fits if fit.provider.lab is lab)
                assert metrics == expected.metrics[comparison]
