import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.extensions.profiles import ProfileReport
from fedcueguard.learning.ferns import apply_cuts, fit_cuts
from fedcueguard.paths import profiles_report_path
from fedcueguard.types import FeatureCut, LogEvent, ProfileKind
from tests.support.tables import write_signed_tables


def test_profiles_study_evaluates_cycles_precisions_lookup_mixtures_and_cuts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["profiles"])
    assert result.exit_code == 0, result.output
    assert LogEvent.PROFILES_EVALUATED in result.output
    report = load_config(profiles_report_path(), ProfileReport)
    rules = study_config().profiles
    kinds = {row.kind for row in report.rows}
    assert ProfileKind.COMPACT_CYCLES in kinds
    assert ProfileKind.UPLOAD_PRECISION in kinds
    assert ProfileKind.LOOKUP_39BIT in kinds
    assert ProfileKind.NEGATIVE_MIXTURE in kinds
    assert ProfileKind.FEATURE_CUT in kinds
    assert len(report.rows) >= (
        len(rules.cycles) + len(rules.precisions) + 1 + len(rules.mixtures) + len(rules.cuts)
    )
    assert report.contrasts
    assert all(row.strict_fits <= row.supported_fits for row in report.rows)


def test_training_cuts_are_fixed_and_expand_columns() -> None:

    train = np.arange(12, dtype=np.float64).reshape(6, 2)
    cuts = fit_cuts([train], FeatureCut.QUARTILES)
    assert apply_cuts(train, cuts).shape == (6, 4)
    assert np.array_equal(apply_cuts(train[:1], cuts), apply_cuts(train, cuts)[:1])
