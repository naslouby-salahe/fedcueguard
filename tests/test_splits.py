from dataclasses import replace

import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.datasets import Programs, load_programs
from fedcueguard.paths import split_report_path
from fedcueguard.splits import build_components, manifest_digest, split_programs
from fedcueguard.types import (
    Architecture,
    DataIntegrityError,
    Rotation,
    Seed,
    SplitRole,
)
from tests.tables import (
    Program,
    altered,
    population,
    settings,
    unknown_manifests,
    write_tables,
)


def _load(programs: list[Program], changes: dict[str, object] | None = None) -> Programs:
    write_tables(programs, settings(programs, unknown_manifests(), changes))
    return load_programs()


def test_programs_come_back_in_hash_order_whatever_the_file_order() -> None:
    programs = _load(list(reversed(population())))
    assert list(programs.hashes) == sorted(programs.hashes)


@pytest.mark.parametrize(
    ("programs", "message"),
    [
        (altered(population(), population()[1].name), "duplicate"),
        (altered(population(), "0" * 32 + "f"), "reserved"),
        ([replace(population()[0], traffic=float("nan")), *population()[1:]], "finite"),
    ],
)
def test_data_that_breaks_the_contract_is_refused(programs: list[Program], message: str) -> None:
    with pytest.raises(DataIntegrityError, match=message):
        _ = _load(programs)


@pytest.mark.parametrize(
    "field",
    ["programs", "benign_programs"],
)
def test_wrong_program_counts_are_refused(field: str) -> None:
    with pytest.raises(DataIntegrityError, match=field):
        _ = _load(population(), {field: 1})


@pytest.mark.parametrize(
    "field", ["panel_lengths_sha256", "windows_sha256", "syscall_totals_sha256"]
)
def test_arrays_that_differ_from_their_digest_are_refused(field: str) -> None:
    with pytest.raises(DataIntegrityError, match=field):
        _ = _load(population(), {field: "0" * 64})


def test_programs_with_the_same_behaviour_form_one_component() -> None:
    programs = _load(population())
    groups = build_components(programs)
    assert sorted(len(group) for group in groups) == [2] * 20


@pytest.mark.parametrize("recipient", list(Architecture))
def test_a_split_never_leaks_between_roles(recipient: Architecture) -> None:
    programs = _load(population())
    groups = build_components(programs)
    manifest = split_programs(programs, groups, Rotation(seed=Seed(41), recipient=recipient))
    chosen = [name for names in manifest.roles.values() for name in names]
    group_of = {programs.hashes[index]: number for number, g in enumerate(groups) for index in g}
    assert len({group_of[name] for name in chosen}) == len(chosen)
    assert recipient not in manifest.roles
    assert set(manifest.roles[SplitRole.CALIBRATION]) <= programs.benign
    assert all(list(names) == sorted(names) for names in manifest.roles.values())


def test_the_splits_command_stops_on_a_digest_that_does_not_match() -> None:
    write_tables(population(), settings(population(), unknown_manifests()))
    result = CliRunner().invoke(app, ["splits"])
    assert isinstance(result.exception, DataIntegrityError)
    assert not split_report_path().exists()


def test_the_splits_command_writes_the_verified_manifests() -> None:
    programs = _load(population())
    groups = build_components(programs)
    expected = {
        41: {
            str(recipient): manifest_digest(
                split_programs(programs, groups, Rotation(seed=Seed(41), recipient=recipient))
            )
            for recipient in Architecture
        }
    }
    write_tables(population(), settings(population(), expected))
    result = CliRunner().invoke(app, ["splits"])
    assert result.exit_code == 0, result.output
    assert split_report_path().is_file()


def test_non_finite_traffic_windows_are_refused() -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()), window_value=float("inf"))
    with pytest.raises(DataIntegrityError, match="windows must be finite"):
        _ = load_programs()


def test_behaviour_seen_only_at_the_recipient_never_becomes_training_data() -> None:
    lonely = [replace(item, arch=Architecture.ARM) for item in population()]
    programs = _load(lonely)
    groups = build_components(programs)
    rotation = Rotation(seed=Seed(41), recipient=Architecture.ARM)
    manifest = split_programs(programs, groups, rotation)
    assert not any(manifest.roles[site] for site in Architecture if site in manifest.roles)
    assert manifest.roles[SplitRole.TEST]
