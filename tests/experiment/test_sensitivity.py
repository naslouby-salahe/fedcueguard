import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import (
    SplitReport,
    build_components,
    reproduce_splits,
    split_programs,
)
from fedcueguard.experiment.studies.sources.sensitivity import SensitivityReport, sensitivity_report
from fedcueguard.paths import sensitivity_report_path
from fedcueguard.types import Architecture, Rotation, Seed, SplitRole
from tests.support.tables import write_signed_tables


def test_shared_component_draws_cover_the_original_and_filtered_panels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    run = CliRunner().invoke(app, ["sensitivity"])
    assert run.exit_code == 0, run.output
    found = load_config(sensitivity_report_path(), SensitivityReport)
    expected = len(study_config().expected_manifests) * len(Architecture)
    assert len(found.all) == len(found.unused) == expected
    assert any(full.estimates for full in found.all)
    for full, filtered in zip(found.all, found.unused, strict=True):
        assert full.rotation == filtered.rotation
        assert full.benign >= filtered.benign
        assert full.positive >= filtered.positive
        for result in full.estimates:
            assert len(result.draws) == study_config().uncertainty.draws
            assert 0 <= result.observed <= 1


def test_filter_removes_reused_components_across_seeds_and_keeps_full_panel_estimates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5}, count=200)
    programs = load_programs()
    splits = reproduce_splits(programs)
    groups = build_components(programs)
    extra = tuple(
        split_programs(programs, groups, Rotation(seed=Seed(42), recipient=lab))
        for lab in Architecture
    )
    expanded = SplitReport(components=splits.components, manifests=splits.manifests + extra)
    found = sensitivity_report(programs, expanded)
    adapted = {name for m in expanded.manifests for name in m.roles[SplitRole.ADAPT]}
    removed = {
        name
        for group in groups
        if any(programs.hashes[i] in adapted for i in group)
        for name in (programs.hashes[index] for index in group)
    }
    assert any(
        a.benign + a.positive > b.benign + b.positive
        for a, b in zip(found.all, found.unused, strict=True)
    )
    for manifest, filtered in zip(expanded.manifests, found.unused, strict=True):
        assert filtered.positive + filtered.benign == len(
            set(manifest.roles[SplitRole.TEST]) - removed
        )
    assert found.all[: len(splits.manifests)] == sensitivity_report(programs, splits).all
