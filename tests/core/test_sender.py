from typing import cast

import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config
from fedcueguard.core.cue import standardize
from fedcueguard.core.sender import screen_sender
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.paths import screen_report_path
from fedcueguard.types import (
    Architecture,
    FloatMatrix,
    FloatVector,
    ItemCount,
    LogEvent,
    PermutationStatus,
    Rotation,
    RotationLab,
    Seed,
)
from tests.support.tables import (
    population,
    settings,
    true_manifests,
    unknown_manifests,
    write_tables,
)

ROTATION = Rotation(seed=Seed(41), recipient=Architecture.MIPS)


def _sender(lab: Architecture = Architecture.ARM) -> RotationLab:
    return RotationLab(rotation=ROTATION, lab=lab)


def _passing_rows(limit: int) -> None:
    programs = population()
    document = settings(programs, unknown_manifests())
    sender = cast("dict[str, object]", document["sender"])
    write_tables(programs, {**document, "sender": {**sender, "passing_rows": int(limit)}})


def _lab(programs: int, strength: float) -> tuple[FloatVector, FloatMatrix]:
    generator = np.random.default_rng(0)
    hosts = generator.integers(0, 2, size=(programs, 3)).astype(np.float64)
    cue = strength * hosts[:, 0] + generator.random(programs)
    return cue, hosts


def test_standardizing_centres_and_scales_by_the_population_spread() -> None:
    scaled = standardize(np.array([1.0, 2.0, 6.0]))
    assert scaled.mean() == pytest.approx(0)
    assert np.square(scaled).mean() == pytest.approx(1)


def test_a_constant_cue_standardizes_to_zero_despite_rounding() -> None:
    assert not standardize(np.full(3, 0.1)).any()


def test_a_cue_that_follows_the_host_behaviour_passes() -> None:
    cue, hosts = _lab(60, strength=5)
    result = screen_sender(cue, hosts, _sender())
    assert (result.qualifying_rows, result.status) == (ItemCount(1), PermutationStatus.PASSED)


def test_mispaired_host_rows_are_rejected() -> None:
    cue, hosts = _lab(60, strength=5)
    shuffled = np.roll(hosts, 1, axis=0)
    result = screen_sender(cue, shuffled, _sender())
    assert result.status is PermutationStatus.REJECTED


def test_an_uninformative_constant_cue_never_passes() -> None:
    _, hosts = _lab(30, strength=0)
    result = screen_sender(np.full(30, 0.3), hosts, _sender())
    assert (result.qualifying_rows, result.status) == (ItemCount(1000), PermutationStatus.REJECTED)


def test_a_lab_with_no_training_programs_never_passes() -> None:
    result = screen_sender(np.empty(0), np.empty((0, 3)), _sender())
    assert (result.qualifying_rows, result.status) == (ItemCount(1000), PermutationStatus.REJECTED)


@pytest.mark.parametrize(("lab", "position"), [(Architecture.ARM, 0), (Architecture.X86, 2)])
def test_permutations_follow_the_seed_recipe_of_the_design(
    lab: Architecture, position: int
) -> None:
    cue, hosts = _lab(40, strength=0.4)
    unit = (cue - np.mean(cue, dtype=np.float64)) / np.std(cue, dtype=np.float64)
    generator = np.random.default_rng([41, 1, position, 822])
    panel = [unit, *[generator.permutation(unit).astype(np.float64) for _ in range(999)]]
    energies = [np.sum(np.square(row @ hosts / len(unit)), dtype=np.float64) for row in panel]
    expected = sum(energy >= energies[0] - 1e-12 for energy in energies)
    assert 1 < expected < 1000
    assert screen_sender(cue, hosts, _sender(lab)).qualifying_rows == expected


def test_the_pass_limit_is_inclusive() -> None:
    cue, hosts = _lab(40, strength=0.4)
    rows = screen_sender(cue, hosts, _sender()).qualifying_rows
    for limit, status in [(rows, PermutationStatus.PASSED), (rows - 1, PermutationStatus.REJECTED)]:
        _passing_rows(limit)
        outcome = screen_sender(cue, hosts, _sender())
        assert outcome.status is status


def test_the_screen_command_tests_every_lab_of_every_split() -> None:
    programs = population(200)
    write_tables(programs, settings(programs, true_manifests(programs)))
    result = CliRunner().invoke(app, ["screen"])
    assert result.exit_code == 0, result.output
    report = load_config(screen_report_path(), SenderReport)
    senders = {(item.sender.rotation.recipient, item.sender.lab) for item in report.results}
    assert len(senders) == len(report.results) == 12
    assert all(recipient is not lab for recipient, lab in senders)
    assert LogEvent.SENDERS_SCREENED in result.output
