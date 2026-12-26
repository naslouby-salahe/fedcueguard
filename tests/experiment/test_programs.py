import csv
from pathlib import Path

import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config
from fedcueguard.datasets.holdout import program_splits
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import build_components, reproduce_splits
from fedcueguard.experiment.adaptive.programs import ProgramReport, conditions
from fedcueguard.experiment.replay.isolated import replay
from fedcueguard.paths import program_report_path
from fedcueguard.types import (
    Architecture,
    ProgramCase,
    ProgramMethod,
    ProxyFault,
    SplitRole,
)
from tests.support.tables import (
    population,
    settings,
    true_manifests,
    with_rules,
    write_signed_tables,
    write_tables,
)


@pytest.mark.parametrize("case", list(ProgramCase))
def test_faults_are_crossed_only_with_standard_rotations(case: ProgramCase) -> None:
    trials = list(conditions(case))
    assert len(set(trials)) == len(trials)
    assert sum(t.fault is ProxyFault.CLEAN for t in trials) == 1
    if case is ProgramCase.STANDARD:
        assert len(trials) == 13
        assert {t.rate for t in trials} == {0, 0.1, 0.2}
        assert {t.repeat for t in trials} == {0, 1, 2}
    else:
        assert len(trials) == 1


def test_program_experiment_trains_without_saved_results(monkeypatch: pytest.MonkeyPatch) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5, "excess_probability": 0.5})
    result = CliRunner().invoke(app, ["experiment"])
    assert result.exit_code == 0, result.output
    report = load_config(program_report_path(), ProgramReport)
    assert {fit.method for fit in report.fits} == set(ProgramMethod)
    assert len(report.fits) == sum(summary.fits for summary in report.summaries)
    for fit in report.fits:
        assert fit.any_hit >= fit.first_window_hit
        assert fit.any_hit >= fit.coverage
        assert fit.training_bytes > 0
        assert fit.detector_bytes > 0
        assert len(fit.detector_sha256) == 64
    assert all(
        row.minimum_coverage <= row.coverage and row.fpr <= row.worst_fpr
        for row in report.summaries
    )


def test_matched_support_keeps_recipient_programs_and_disjoint_components() -> None:
    population_rows = population(200)
    document = settings(population_rows, true_manifests(population_rows))
    document = with_rules(document, "generalization", {"calibration_size": 2, "arm_calibration": 2})
    write_tables(population_rows, document)
    programs = load_programs()
    owner = {
        programs.hashes[k]: i for i, group in enumerate(build_components(programs)) for k in group
    }
    cases = list(program_splits(programs, reproduce_splits(programs)))
    for lab in Architecture:
        selected = {s.case: s.manifest.roles for s in cases if s.manifest.rotation.recipient == lab}
        assert set(selected) == set(ProgramCase)
        excluded = selected[ProgramCase.EXCLUDED]
        matched = selected[ProgramCase.SCARCE]
        for role in (SplitRole.TEST, SplitRole.CALIBRATION):
            assert excluded[role] == matched[role]
        for source in Architecture:
            if source != lab:
                assert len(excluded[source]) == len(matched[source])
                assert set(excluded[source]) <= programs.benign
        for roles in (excluded, matched):
            ids = [owner[h] for names in roles.values() for h in names]
            assert len(ids) == len(set(ids))


def test_isolated_sources_replay_both_weighting_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5, "excess_probability": 0.5})
    replay(Path("results"))
    with Path("results/evidence/isolated_labs.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert rows
    for rotation in {row["rotation"] for row in rows}:
        group = [row for row in rows if row["rotation"] == rotation]
        assert len(group) == 6
        assert len({row["source"] for row in group}) == 3
        for source in {row["source"] for row in group}:
            assert {row["method"] for row in group if row["source"] == source} == {
                "plain",
                "guarded",
            }
